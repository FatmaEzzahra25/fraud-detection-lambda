"""Bilan du rejeu : metriques des alertes du service, coherence avec l'evaluation hors-ligne,
latence simulee, couverture des profils, doublons/invalides ; exporte alertes (CSV) et tableau de bord (HTML).

Usage : python stream/report_stream.py --run run1
"""
import argparse, html, json, os, sqlite3, sys

import joblib
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "ml"))
from common import FEATURES, metrics   # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--run", default="run1")
    ap.add_argument("--version", default="v1")
    ap.add_argument("--db", default=None)
    a = ap.parse_args()
    db = a.db or os.path.join(a.root, "serving", "service_%s.sqlite" % a.run)
    res_dir = os.path.join(a.root, "results")
    os.makedirs(res_dir, exist_ok=True)

    conn = sqlite3.connect(db)
    sc = pd.read_sql_query("SELECT * FROM scored ORDER BY event_id", conn)
    dead = pd.read_sql_query("SELECT reason, COUNT(*) AS n FROM dead_letter GROUP BY reason", conn)
    meta = dict(conn.execute("SELECT key, value FROM run_meta"))
    with open(os.path.join(a.root, "models", "thresholds_%s.json" % a.version), encoding="utf-8") as f:
        card = json.load(f)
    thr = card["thresholds"]

    # --- verite terrain (UNIQUEMENT pour l'evaluation, jamais entree du score)
    lab = pd.read_csv(os.path.join(a.root, "data", "split", "test.csv"), usecols=["event_id", "isFraud"])
    sc = sc.merge(lab, on="event_id", how="left")
    assert sc["isFraud"].notna().all(), "evenement du service absent du test"

    out = {"run": a.run, "events_scored": int(len(sc)), "distinct_event_ids": int(sc["event_id"].nunique()),
           "run_meta": meta,
           "invalid_by_reason": {r.reason: int(r.n) for r in dead.itertuples()}}

    out["metrics_stream"] = {
        "random_forest (alerte du service)": metrics(sc["isFraud"], sc["rf_score"], thr["random_forest"]),
        "rule": metrics(sc["isFraud"], sc["rule_score"], thr["rule"]),
        "logreg": metrics(sc["isFraud"], sc["lr_score"], thr["logreg"]),
    }

    # --- coherence : memes scores que l'evaluation hors-ligne (data/ml/test.csv) pour les memes evenements
    off = pd.read_csv(os.path.join(a.root, "data", "ml", "test.csv"))
    off = off[off["event_id"].isin(sc["event_id"])].sort_values("event_id")
    rf = joblib.load(os.path.join(a.root, "models", "rf_%s.joblib" % a.version))
    rf.set_params(n_jobs=-1)
    off_rf = rf.predict_proba(off[FEATURES])[:, 1]
    merged = sc.set_index("event_id").loc[off["event_id"]]
    diff = np.abs(merged["rf_score"].values - off_rf)
    out["consistency_vs_offline"] = {
        "events_compared": int(len(off)),
        "max_abs_diff_rf_score": float(diff.max()) if len(diff) else None,
        "alerts_stream": int(merged["rf_alert"].sum()),
        "alerts_offline": int((off_rf >= thr["random_forest"]).sum()),
        "same_alert_decision": bool(((off_rf >= thr["random_forest"]).astype(int) == merged["rf_alert"].values).all()),
    }

    lat = sc["latency_ms"].dropna()
    out["latency_ms"] = {"n": int(len(lat)), "median": round(float(lat.median()), 1) if len(lat) else None,
                         "p95": round(float(lat.quantile(0.95)), 1) if len(lat) else None,
                         "max": round(float(lat.max()), 1) if len(lat) else None,
                         "note": "latence du REJEU SIMULE : instant du scoring - instant de publication (inclut l'attente en file)"}
    out["coverage"] = {"share_without_account_profile": round(float(1 - sc["has_account_profile"].mean()), 6),
                       "view_versions": sorted(sc["view_version"].unique().tolist()),
                       "as_of_steps": sorted(int(x) for x in sc["as_of_step"].unique()),
                       "min_step_scored": int(sc["step"].min()), "max_step_scored": int(sc["step"].max())}

    with open(os.path.join(res_dir, "stream_report_%s.json" % a.run), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    alerts = sc[sc["alert"] == 1][["event_id", "step", "type", "amount", "account", "rf_score", "rule_alert",
                                   "has_account_profile", "model_version", "view_version", "reason"]]
    alerts.to_csv(os.path.join(res_dir, "alerts_%s.csv" % a.run), index=False)

    # --- tableau de bord statique (filtre par type et par score)
    top = alerts.sort_values("rf_score", ascending=False).head(3000)
    rows = top.to_dict(orient="records")
    m = out["metrics_stream"]["random_forest (alerte du service)"]
    page = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Alertes P02</title>
<style>body{font-family:system-ui,sans-serif;margin:20px;background:#fafafa;color:#222}
.k{display:inline-block;margin:0 12px 12px 0;padding:8px 14px;background:#fff;border:1px solid #ddd;border-radius:8px}
table{border-collapse:collapse;width:100%%;background:#fff}td,th{border-bottom:1px solid #eee;padding:4px 8px;font-size:13px;text-align:left}
th{background:#f0f0f0}</style><h2>Alertes de fraude potentielle (rejeu simule - indicateurs d'investigation, pas des preuves)</h2>
<div><span class="k">Evenements scores : <b>%d</b></span><span class="k">Alertes : <b>%d</b></span>
<span class="k">Precision : <b>%.3f</b></span><span class="k">Recall : <b>%.3f</b></span>
<span class="k">Latence mediane / p95 (ms) : <b>%s / %s</b></span>
<span class="k">Modele %s - vue batch %s (as_of=%s)</span></div>
<p>Type : <select id="t"><option value="">tous</option><option>TRANSFER</option><option>CASH_OUT</option><option>PAYMENT</option><option>CASH_IN</option><option>DEBIT</option></select>
Score min : <input id="s" type="number" step="0.01" value="0" style="width:70px"> <span id="c"></span></p>
<table><thead><tr><th>event</th><th>step</th><th>type</th><th>montant</th><th>compte</th><th>score RF</th><th>profil compte</th><th>raison</th></tr></thead><tbody id="b"></tbody></table>
<script>const D=%s;function r(){const t=document.getElementById('t').value,s=parseFloat(document.getElementById('s').value)||0;
const x=D.filter(a=>(!t||a.type===t)&&a.rf_score>=s);document.getElementById('c').textContent=x.length+' alertes affichees (top 3000)';
document.getElementById('b').innerHTML=x.slice(0,500).map(a=>'<tr><td>'+a.event_id+'</td><td>'+a.step+'</td><td>'+a.type+'</td><td>'+a.amount.toFixed(2)+'</td><td>'+a.account+'</td><td>'+a.rf_score.toFixed(3)+'</td><td>'+(a.has_account_profile?'oui':'non')+'</td><td>'+a.reason+'</td></tr>').join('');}
document.getElementById('t').onchange=r;document.getElementById('s').oninput=r;r();</script></html>""" % (
        len(sc), int(sc["alert"].sum()), m["precision"], m["recall"], out["latency_ms"]["median"], out["latency_ms"]["p95"],
        html.escape(card["version"]), html.escape(",".join(out["coverage"]["view_versions"])),
        ",".join(str(x) for x in out["coverage"]["as_of_steps"]),
        json.dumps(rows, ensure_ascii=False).replace("</", "<\\/"))
    with open(os.path.join(res_dir, "dashboard_%s.html" % a.run), "w", encoding="utf-8") as f:
        f.write(page)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
