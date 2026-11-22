"""Code PARTAGE entre l'entrainement et le scoring en flux : memes variables, memes metriques.

Variables autorisees : type, amount, moment simule (heure = step % 24), profils MapReduce
(par type et par compte). JAMAIS : isFraud (etiquette), isFlaggedFraud, les 4 soldes,
les identifiants nameOrig / nameDest, le step brut.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             precision_recall_curve)

TYPES = ["PAYMENT", "TRANSFER", "CASH_OUT", "CASH_IN", "DEBIT"]

FEATURES = [
    "amount", "log_amount", "hour",
    "type_PAYMENT", "type_TRANSFER", "type_CASH_OUT", "type_CASH_IN", "type_DEBIT",
    "has_type_ref", "rel_type_mean", "amount_over_type_max",
    "has_acct_hist", "acct_n_hist", "rel_acct_mean", "acct_rate_tc", "acct_age",
]

FORBIDDEN = {"isFraud", "isFlaggedFraud", "oldbalanceOrg", "newbalanceOrig",
             "oldbalanceDest", "newbalanceDest", "nameOrig", "nameDest", "step", "event_id"}
assert not (set(FEATURES) & FORBIDDEN), "variable interdite dans FEATURES"

# Colonnes de reference attendues dans `ev` (NaN quand le profil n'existe pas) :
REF_COLS = ["type_mean", "type_max", "acct_n", "acct_mean", "acct_max", "acct_rate_tc", "acct_last_step"]


def make_features(ev):
    """ev : DataFrame avec step, type, amount + REF_COLS. Valeurs manquantes -> valeur neutre FIXE
    (pas apprise sur les donnees) + indicateur has_* : le modele sait qu'un profil manquait."""
    amount = ev["amount"].astype(float)
    step = ev["step"].astype(int)
    out = pd.DataFrame(index=ev.index)
    out["amount"] = amount
    out["log_amount"] = np.log1p(amount)
    out["hour"] = step % 24
    for t in TYPES:
        out["type_" + t] = (ev["type"] == t).astype(int)

    has_t = (ev["type_mean"] > 0)                       # NaN > 0 -> False
    tmax = ev["type_max"].fillna(0.0)
    out["has_type_ref"] = has_t.astype(int)
    out["rel_type_mean"] = np.where(has_t, np.log1p(amount) - np.log1p(ev["type_mean"].fillna(0.0)), 0.0)
    out["amount_over_type_max"] = np.where(has_t & (tmax > 0), amount / tmax.where(tmax > 0, 1.0), 0.0)

    has_a = ev["acct_n"].notna()
    out["has_acct_hist"] = has_a.astype(int)
    out["acct_n_hist"] = ev["acct_n"].fillna(0.0)
    out["rel_acct_mean"] = np.where(has_a, np.log1p(amount) - np.log1p(ev["acct_mean"].fillna(0.0)), 0.0)
    out["acct_rate_tc"] = ev["acct_rate_tc"].fillna(0.0)
    out["acct_age"] = np.where(has_a, step - ev["acct_last_step"].fillna(0.0), 0.0)
    return out[FEATURES]


def rule_score(feats):
    """Regle explicable : un TRANSFER ou CASH_OUT dont le montant depasse largement la moyenne
    historique de son type est suspect. Score = log(montant / moyenne_type) pour ces 2 types,
    -10 sinon. L'alerte est declenchee si score >= seuil (seuil choisi sur la validation)."""
    is_tc = (feats["type_TRANSFER"] + feats["type_CASH_OUT"]) > 0
    ok = is_tc & (feats["has_type_ref"] == 1)
    return np.where(ok, feats["rel_type_mean"], -10.0)


def best_f1_threshold(y, score):
    """Seuil maximisant le F1 (a appeler UNIQUEMENT sur la validation)."""
    p, r, thr = precision_recall_curve(y, score)
    p, r = p[:-1], r[:-1]
    f1 = np.where(p + r > 0, 2 * p * r / np.maximum(p + r, 1e-12), 0.0)
    i = int(np.argmax(f1))
    return float(thr[i])


def metrics(y, score, thr):
    y = np.asarray(y).astype(int)
    pred = (np.asarray(score) >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    tn, fp, fn, tp = int(tn), int(fp), int(fn), int(tp)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "threshold": float(thr),
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
        "pr_auc": round(float(average_precision_score(y, score)), 4),
        "false_alert_rate": round(fp / (fp + tn), 6) if fp + tn else 0.0,
        "alerts": tp + fp, "n": int(len(y)), "fraud": int(y.sum()),
    }
