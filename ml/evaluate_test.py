"""Evalue UNE FOIS, sur le test, les modeles et seuils geles par train_model.py.
Refuse de relancer si results/test_metrics_<version>.json existe (sauf --force).

Usage : python ml/evaluate_test.py [--root .] [--version v1] [--force]
"""
import argparse, json, os, sys

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FEATURES, metrics, rule_score


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--version", default="v1")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    models = os.path.join(a.root, "models")
    results = os.path.join(a.root, "results")
    out_json = os.path.join(results, "test_metrics_%s.json" % a.version)
    if os.path.exists(out_json) and not a.force:
        sys.exit("Test deja evalue pour %s (%s). Les resultats du test ne se recalculent pas." % (a.version, out_json))

    with open(os.path.join(models, "thresholds_%s.json" % a.version), encoding="utf-8") as f:
        card = json.load(f)
    thr = card["thresholds"]
    lr = joblib.load(os.path.join(models, "logreg_%s.joblib" % a.version))
    rf = joblib.load(os.path.join(models, "rf_%s.joblib" % a.version))

    test = pd.read_csv(os.path.join(a.root, "data", "ml", "test.csv"))
    X, y = test[FEATURES], test["isFraud"]
    is_tc = ((X["type_TRANSFER"] + X["type_CASH_OUT"]) > 0).astype(float).values
    scores = {
        "type_seul (TRANSFER/CASH_OUT = alerte)": (is_tc, 1.0),
        "rule": (rule_score(X), thr["rule"]),
        "logreg": (lr.predict_proba(X)[:, 1], thr["logreg"]),
        "random_forest": (rf.predict_proba(X)[:, 1], thr["random_forest"]),
    }
    res = {k: metrics(y, s, t) for k, (s, t) in scores.items()}
    res["_coverage"] = {
        "events": int(len(test)), "scored": int(len(test)),
        "share_with_account_history": round(float(X["has_acct_hist"].mean()), 6),
        "share_without_account_history": round(1 - float(X["has_acct_hist"].mean()), 6),
        "share_with_type_ref": round(float(X["has_type_ref"].mean()), 6),
        "model_version": card["version"],
    }
    os.makedirs(results, exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)

    lines = ["| Methode | Precision | Recall | F1 | PR-AUC | Taux fausses alertes | TP | FP | FN | TN |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for k, m in res.items():
        if k.startswith("_"):
            continue
        lines.append("| %s | %.4f | %.4f | %.4f | %.4f | %.4f%% | %d | %d | %d | %d |" % (
            k, m["precision"], m["recall"], m["f1"], m["pr_auc"], 100 * m["false_alert_rate"],
            m["tp"], m["fp"], m["fn"], m["tn"]))
    with open(os.path.join(results, "test_metrics_%s.md" % a.version), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("\nCouverture :", json.dumps(res["_coverage"], ensure_ascii=False))

    try:                                                              # courbes PR (optionnel)
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from sklearn.metrics import precision_recall_curve
        plt.figure(figsize=(6, 4))
        for k in ("rule", "logreg", "random_forest"):
            p, r, _ = precision_recall_curve(y, scores[k][0])
            plt.plot(r, p, label="%s (AP=%.3f)" % (k, res[k]["pr_auc"]))
        plt.xlabel("Recall"); plt.ylabel("Precision"); plt.title("Courbes PR - test (steps 601-743)")
        plt.legend(); plt.grid(alpha=.3); plt.tight_layout()
        plt.savefig(os.path.join(results, "pr_curve_test_%s.png" % a.version), dpi=150)
    except Exception as e:                                            # pragma: no cover
        print("(courbe PR non generee :", e, ")")


if __name__ == "__main__":
    main()
