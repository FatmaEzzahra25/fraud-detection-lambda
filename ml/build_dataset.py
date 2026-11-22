"""Construit les tables ML a partir du split (data/split) et des exports MR2 (data/export).

Deux regimes (voir rapport) :
  * TRAIN (steps <= as_of) : profils MR2 "glissants" (strictement passes) -> features_history
  * VAL / TEST (steps > as_of) : profils MR2 GELES a as_of -> batch_view (ce que le scoring en flux lira)
Lecture par morceaux : fonctionne meme avec peu de memoire. Seules les colonnes autorisees sont lues
(isFraud = etiquette ; les soldes et isFlaggedFraud ne sont jamais charges).

Usage : python ml/build_dataset.py [--root .] [--as-of 500] [--neg-rate 0.07] [--seed 42]
"""
import argparse, datetime, json, os, platform, sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FEATURES, make_features

USECOLS = ["event_id", "step", "type", "amount", "nameOrig", "isFraud"]
PROFILE_COLS = ["entity", "step", "n_w", "sum_w", "n_hist", "sum_hist", "mean_hist", "max_hist",
                "rate", "last_prev", "has"]
VIEW_COLS = ["entity", "as_of", "n_hist", "sum_hist", "mean_hist", "max_hist", "rate", "last_step",
             "n_w", "sum_w", "version"]


def read_events(path, **kw):
    return pd.read_csv(path, usecols=USECOLS, dtype={"nameOrig": str, "type": str}, **kw)


def load_type_rolling(path):
    df = pd.read_csv(path, header=None, names=PROFILE_COLS, dtype={"entity": str})
    df = df.rename(columns={"entity": "type", "mean_hist": "type_mean", "max_hist": "type_max"})
    df = df[["type", "step", "type_mean", "type_max"]]
    assert not df.duplicated(["type", "step"]).any(), "cles (type, step) dupliquees"
    return df


def load_account_rolling(path):
    df = pd.read_csv(path, header=None, names=PROFILE_COLS, dtype={"entity": str})
    df = df[df["has"] == 1].rename(columns={
        "entity": "nameOrig", "n_hist": "acct_n", "mean_hist": "acct_mean", "max_hist": "acct_max",
        "rate": "acct_rate_tc", "last_prev": "acct_last_step"})
    df = df[["nameOrig", "step", "acct_n", "acct_mean", "acct_max", "acct_rate_tc", "acct_last_step"]]
    assert not df.duplicated(["nameOrig", "step"]).any(), "cles (compte, step) dupliquees"
    return df


def load_type_view(path):
    df = pd.read_csv(path, header=None, names=VIEW_COLS, dtype={"entity": str})
    return df.rename(columns={"entity": "type", "mean_hist": "type_mean", "max_hist": "type_max"})[
        ["type", "type_mean", "type_max"]]


def load_account_view(path, needed):
    """Lit la vue batch par compte en flux et ne garde que les comptes necessaires."""
    parts = []
    for ch in pd.read_csv(path, header=None, names=VIEW_COLS, dtype={"entity": str}, chunksize=1_000_000):
        parts.append(ch[ch["entity"].isin(needed)])
    df = pd.concat(parts) if parts else pd.DataFrame(columns=VIEW_COLS)
    df = df.rename(columns={"entity": "nameOrig", "n_hist": "acct_n", "mean_hist": "acct_mean",
                            "max_hist": "acct_max", "rate": "acct_rate_tc", "last_step": "acct_last_step"})
    df = df[["nameOrig", "acct_n", "acct_mean", "acct_max", "acct_rate_tc", "acct_last_step"]]
    assert not df.duplicated(["nameOrig"]).any()
    return df


def finish(ev):
    """ev (avec refs fusionnees) -> table ML : meta + variables + etiquette."""
    feats = make_features(ev)
    out = pd.concat([ev[["event_id", "step"]].reset_index(drop=True), feats.reset_index(drop=True)], axis=1)
    out["isFraud"] = ev["isFraud"].astype(int).values
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--as-of", type=int, default=500)
    ap.add_argument("--neg-rate", type=float, default=0.07, help="fraction de transactions NON frauduleuses gardees (train seulement)")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    split = os.path.join(a.root, "data", "split")
    exp = os.path.join(a.root, "data", "export")
    out_dir = os.path.join(a.root, "data", "ml")
    os.makedirs(out_dir, exist_ok=True)
    for f in ("train_sample.csv", "val.csv", "test.csv"):
        if os.path.exists(os.path.join(out_dir, f)):
            sys.exit("Refus d'ecraser %s (supprime data\\ml pour regenerer)." % f)

    # ---------- TRAIN : profils glissants ----------
    type_roll = load_type_rolling(os.path.join(exp, "type_features.csv"))
    acct_roll = load_account_rolling(os.path.join(exp, "account_features_with_history.csv"))
    rng = np.random.RandomState(a.seed)
    parts, n_train, n_fraud_train, n_kept_neg, max_step_train = [], 0, 0, 0, 0
    for ch in read_events(os.path.join(split, "train.csv"), chunksize=500_000):
        n_train += len(ch)
        max_step_train = max(max_step_train, int(ch["step"].max()))
        fraud = ch["isFraud"] == 1
        n_fraud_train += int(fraud.sum())
        keep = fraud | (rng.random_sample(len(ch)) < a.neg_rate)   # echantillon d'entrainement UNIQUEMENT
        n_kept_neg += int((keep & ~fraud).sum())
        ch = ch[keep]
        ch = ch.merge(type_roll, on=["type", "step"], how="left").merge(acct_roll, on=["nameOrig", "step"], how="left")
        parts.append(finish(ch))
    assert max_step_train <= a.as_of, "le train contient des steps > as_of (fuite)"
    train = pd.concat(parts, ignore_index=True)
    train.to_csv(os.path.join(out_dir, "train_sample.csv"), index=False)

    # ---------- VAL / TEST : vue batch gelee a as_of ----------
    val_ev = read_events(os.path.join(split, "val.csv"))
    test_ev = read_events(os.path.join(split, "test.csv"))
    for name, ev in (("val", val_ev), ("test", test_ev)):
        assert ev["step"].min() > a.as_of, name + " contient des steps <= as_of (fuite)"
    needed = set(val_ev["nameOrig"]) | set(test_ev["nameOrig"])
    type_view = load_type_view(os.path.join(exp, "type_view.csv"))
    acct_view = load_account_view(os.path.join(exp, "account_view.csv"), needed)

    manifest = {
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "as_of_step": a.as_of, "seed": a.seed, "neg_rate_train": a.neg_rate,
        "python": platform.python_version(), "pandas": pd.__version__, "numpy": np.__version__,
        "features": FEATURES,
        "train": {"source_rows": n_train, "source_fraud": n_fraud_train,
                  "kept_rows": int(len(train)), "kept_fraud": int(train["isFraud"].sum()),
                  "kept_negatives": n_kept_neg,
                  "share_with_account_history": round(float(train["has_acct_hist"].mean()), 6),
                  "share_with_type_ref": round(float(train["has_type_ref"].mean()), 6)},
    }
    for name, ev in (("val", val_ev), ("test", test_ev)):
        ev = ev.merge(type_view, on="type", how="left").merge(acct_view, on="nameOrig", how="left")
        tab = finish(ev)
        tab.to_csv(os.path.join(out_dir, name + ".csv"), index=False)
        manifest[name] = {"rows": int(len(tab)), "fraud": int(tab["isFraud"].sum()),
                          "share_with_account_history": round(float(tab["has_acct_hist"].mean()), 6),
                          "share_with_type_ref": round(float(tab["has_type_ref"].mean()), 6)}
    with open(os.path.join(out_dir, "dataset_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
