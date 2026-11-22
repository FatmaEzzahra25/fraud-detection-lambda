"""Entraine la regle + regression logistique + Random Forest sur le train (echantillon),
choisit les seuils sur la VALIDATION, puis GELE modeles et seuils. Ne touche jamais au test.

Usage : python ml/train_model.py [--root .] [--seed 42] [--version v1]
"""
import argparse, datetime, json, os, platform, sys

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FEATURES, best_f1_threshold, metrics, rule_score


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--version", default="v1")
    a = ap.parse_args()
    ml = os.path.join(a.root, "data", "ml")
    models = os.path.join(a.root, "models")
    results = os.path.join(a.root, "results")
    os.makedirs(models, exist_ok=True); os.makedirs(results, exist_ok=True)
    frozen = os.path.join(models, "thresholds_%s.json" % a.version)
    if os.path.exists(frozen):
        sys.exit("Modele %s deja gele (%s). Change --version ou supprime models\\ pour recommencer." % (a.version, frozen))

    train = pd.read_csv(os.path.join(ml, "train_sample.csv"))
    val = pd.read_csv(os.path.join(ml, "val.csv"))
    Xtr, ytr = train[FEATURES], train["isFraud"]
    Xva, yva = val[FEATURES], val["isFraud"]

    lr = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000, random_state=a.seed))
    lr.fit(Xtr, ytr)
    rf = RandomForestClassifier(n_estimators=200, max_depth=12, min_samples_leaf=5,
                                class_weight="balanced_subsample", n_jobs=-1, random_state=a.seed)
    rf.fit(Xtr, ytr)

    scores_val = {
        "rule": rule_score(Xva),
        "logreg": lr.predict_proba(Xva)[:, 1],
        "random_forest": rf.predict_proba(Xva)[:, 1],
    }
    thresholds = {k: best_f1_threshold(yva, s) for k, s in scores_val.items()}
    val_metrics = {k: metrics(yva, scores_val[k], thresholds[k]) for k in scores_val}

    joblib.dump(lr, os.path.join(models, "logreg_%s.joblib" % a.version))
    joblib.dump(rf, os.path.join(models, "rf_%s.joblib" % a.version))
    card = {
        "version": a.version, "trained_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "seed": a.seed, "features": FEATURES,
        "train_rows": int(len(train)), "train_fraud": int(ytr.sum()),
        "threshold_selection": "maximum de F1 sur la validation (steps 501-600), jamais sur le test",
        "rule": "alerte si type in {TRANSFER, CASH_OUT} et log(montant / moyenne historique du type) >= seuil",
        "python": platform.python_version(), "scikit-learn": sklearn.__version__,
        "pandas": pd.__version__, "numpy": np.__version__,
        "thresholds": thresholds,
    }
    with open(frozen, "w", encoding="utf-8") as f:                      # ecrit EN DERNIER : marque le gel
        json.dump(card, f, indent=2, ensure_ascii=False)
    with open(os.path.join(results, "val_metrics_%s.json" % a.version), "w", encoding="utf-8") as f:
        json.dump(val_metrics, f, indent=2)
    print(json.dumps({"thresholds": thresholds, "validation": val_metrics}, indent=2))
    imp = sorted(zip(FEATURES, rf.feature_importances_), key=lambda t: -t[1])[:8]
    print("\nImportance RF (top 8) :", [(n, round(float(v), 3)) for n, v in imp])


if __name__ == "__main__":
    main()
