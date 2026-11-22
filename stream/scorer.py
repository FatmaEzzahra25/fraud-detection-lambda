"""Scoring d'evenements : MEMES variables que l'entrainement (ml/common.py), profils lus dans la vue batch gelee.

Garde anti-fuite : un evenement dont le step est <= as_of_step de la vue est refuse
(il pourrait etre dans les donnees ayant servi a construire les profils).
"""
import json, math, os, sqlite3, sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "ml"))
from common import FEATURES, TYPES, make_features   # noqa: E402

REQUIRED = ("event_id", "step", "type", "amount", "nameOrig")


def validate_event(d):
    """Renvoie None si l'evenement est valide, sinon le motif de rejet."""
    if not isinstance(d, dict):
        return "not_an_object"
    for k in REQUIRED:
        if k not in d or d[k] is None or d[k] == "":
            return "missing_" + k
    try:
        int(d["event_id"]); step = int(d["step"]); amount = float(d["amount"])
    except (TypeError, ValueError):
        return "bad_number"
    if not math.isfinite(amount) or amount < 0:
        return "bad_amount"
    if step < 1:
        return "bad_step"
    if d["type"] not in TYPES:
        return "unknown_type"
    return None


class Scorer:
    def __init__(self, root, version="v1", view_db=None):
        models = os.path.join(root, "models")
        with open(os.path.join(models, "thresholds_%s.json" % version), encoding="utf-8") as f:
            self.card = json.load(f)
        self.model_version = self.card["version"]
        self.thr = self.card["thresholds"]
        self.rf = joblib.load(os.path.join(models, "rf_%s.joblib" % version))
        self.rf.set_params(n_jobs=1)                       # pas de surcout de threads par evenement
        self.lr = joblib.load(os.path.join(models, "logreg_%s.joblib" % version))
        db = view_db or os.path.join(root, "serving", "batch_view_%s.sqlite" % self.model_version)
        self.view_db = db
        self.conn = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
        meta = dict(self.conn.execute("SELECT key, value FROM meta"))
        self.view_version = meta["view_version"]
        self.as_of = int(meta["as_of_step"])
        self.type_ref = {t: (m, mx) for t, m, mx in
                         self.conn.execute("SELECT type, mean_hist, max_hist FROM type_view")}

    def _lookup_accounts(self, accounts):
        found, accounts = {}, list(set(accounts))
        for i in range(0, len(accounts), 500):
            chunk = accounts[i:i + 500]
            q = ("SELECT account, n_hist, mean_hist, max_hist, rate_tc, last_step FROM account_view "
                 "WHERE account IN (%s)" % ",".join("?" * len(chunk)))
            for r in self.conn.execute(q, chunk):
                found[r[0]] = r[1:]
        return found

    def score_events(self, events):
        """events : liste de dicts VALIDES (voir validate_event) avec step > as_of. Renvoie une liste de dicts."""
        if not events:
            return []
        df = pd.DataFrame({
            "event_id": [int(e["event_id"]) for e in events],
            "step": [int(e["step"]) for e in events],
            "type": [e["type"] for e in events],
            "amount": [float(e["amount"]) for e in events],
            "account": [str(e["nameOrig"]) for e in events],
        })
        if (df["step"] <= self.as_of).any():
            raise ValueError("evenement avec step <= as_of (%d) : fuite potentielle" % self.as_of)
        nan = float("nan")
        df["type_mean"] = df["type"].map(lambda t: self.type_ref.get(t, (nan, nan))[0])
        df["type_max"] = df["type"].map(lambda t: self.type_ref.get(t, (nan, nan))[1])
        acc = self._lookup_accounts(df["account"])
        for j, col in enumerate(["acct_n", "acct_mean", "acct_max", "acct_rate_tc", "acct_last_step"]):
            df[col] = df["account"].map(lambda a, j=j: acc[a][j] if a in acc else nan)
        feats = make_features(df)
        X = feats[FEATURES]
        rf = self.rf.predict_proba(X)[:, 1]
        lr = self.lr.predict_proba(X)[:, 1]
        is_tc = ((X["type_TRANSFER"] + X["type_CASH_OUT"]) > 0) & (X["has_type_ref"] == 1)
        rule = np.where(is_tc, X["rel_type_mean"], -10.0)
        out = []
        for i in range(len(df)):
            rf_alert, lr_alert = bool(rf[i] >= self.thr["random_forest"]), bool(lr[i] >= self.thr["logreg"])
            rule_alert = bool(rule[i] >= self.thr["rule"])
            has_acct = bool(X["has_acct_hist"].iat[i])
            reason = ""
            if rf_alert or rule_alert:
                parts = []
                if rf_alert:
                    parts.append("RF %.3f >= seuil %.3f" % (rf[i], self.thr["random_forest"]))
                if rule_alert:
                    parts.append("regle: montant = %.1fx la moyenne historique des %s (seuil %.1fx)" % (
                        math.exp(rule[i]), df["type"].iat[i], math.exp(self.thr["rule"])))
                if not has_acct:
                    parts.append("compte sans historique (profil par type utilise)")
                reason = " | ".join(parts)
            out.append({
                "event_id": int(df["event_id"].iat[i]), "step": int(df["step"].iat[i]),
                "type": df["type"].iat[i], "amount": float(df["amount"].iat[i]), "account": df["account"].iat[i],
                "has_account_profile": int(has_acct), "view_version": self.view_version, "as_of_step": self.as_of,
                "model_version": self.model_version,
                "rule_score": float(rule[i]), "rule_alert": int(rule_alert),
                "lr_score": float(lr[i]), "lr_alert": int(lr_alert),
                "rf_score": float(rf[i]), "rf_alert": int(rf_alert),
                "alert": int(rf_alert), "reason": reason,
            })
        return out
