"""Audit PaySim par morceaux (chunks) : marche meme avec Python 32 bits / peu de RAM.
Usage: python audit_paysim.py <chemin_csv> <dossier_sortie>
Produit: manifest.json, fraud_per_step.csv, type_counts.csv
"""
import sys, os, json, hashlib, datetime
import pandas as pd

EXPECTED = ["step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig",
            "nameDest", "oldbalanceDest", "newbalanceDest", "isFraud", "isFlaggedFraud"]

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()

def main(csv_path, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    header = pd.read_csv(csv_path, nrows=0).columns.tolist()
    header_ok = header == EXPECTED

    total = 0
    nulls = pd.Series(0, index=EXPECTED, dtype="int64")
    bad_step = bad_amount = bad_fraud = neg_amount = zero_amount = 0
    step_out_of_range = 0
    flagged = 0
    per_step = pd.DataFrame(columns=["n", "fraud"], dtype="int64")
    per_type = pd.DataFrame(columns=["n", "fraud"], dtype="int64")
    amount_max = float("-inf")

    for chunk in pd.read_csv(csv_path, dtype=str, chunksize=500_000):
        total += len(chunk)
        nulls = nulls.add(chunk.isna().sum(), fill_value=0)
        step = pd.to_numeric(chunk["step"], errors="coerce")
        amount = pd.to_numeric(chunk["amount"], errors="coerce")
        fraud = pd.to_numeric(chunk["isFraud"], errors="coerce")
        bad_step += int(step.isna().sum())
        bad_amount += int(amount.isna().sum())
        bad_fraud += int(fraud.isna().sum())
        neg_amount += int((amount < 0).sum())
        zero_amount += int((amount == 0).sum())
        step_out_of_range += int(((step < 1) | (step > 744)).sum())
        flagged += int((pd.to_numeric(chunk["isFlaggedFraud"], errors="coerce") == 1).sum())
        if amount.notna().any():
            amount_max = max(amount_max, float(amount.max()))
        g = pd.DataFrame({"step": step, "type": chunk["type"], "fraud": fraud.fillna(0)})
        s = g.groupby("step")["fraud"].agg(n="size", fraud="sum")
        per_step = per_step.add(s, fill_value=0)
        t = g.groupby("type")["fraud"].agg(n="size", fraud="sum")
        per_type = per_type.add(t, fill_value=0)

    per_step = per_step.astype("int64").sort_index()
    per_type = per_type.astype("int64").sort_values("n", ascending=False)
    per_step["fraud_rate_%"] = (100 * per_step["fraud"] / per_step["n"]).round(4)
    per_type["fraud_rate_%"] = (100 * per_type["fraud"] / per_type["n"]).round(4)
    per_step.to_csv(os.path.join(out_dir, "fraud_per_step.csv"), index_label="step")
    per_type.to_csv(os.path.join(out_dir, "type_counts.csv"), index_label="type")

    n_fraud = int(per_step["fraud"].sum())
    manifest = {
        "source": "PaySim - https://www.kaggle.com/datasets/ealaxi/paysim1 (CC BY-SA 4.0)",
        "file": os.path.basename(csv_path),
        "size_bytes": os.path.getsize(csv_path),
        "sha256": sha256(csv_path),
        "audited_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "header_ok": header_ok,
        "rows": total,
        "positives_fraud": n_fraud,
        "negatives": total - n_fraud,
        "fraud_rate_%": round(100 * n_fraud / total, 4) if total else None,
        "step_min": int(per_step.index.min()), "step_max": int(per_step.index.max()),
        "steps_present": int(len(per_step)),
        "isFlaggedFraud_ones": flagged,
        "quality": {
            "nulls_per_column": {k: int(v) for k, v in nulls.items()},
            "step_non_numeric": bad_step, "amount_non_numeric": bad_amount,
            "isFraud_non_numeric": bad_fraud, "amount_negative": neg_amount,
            "amount_zero": zero_amount, "step_out_of_1_744": step_out_of_range,
            "amount_max": amount_max,
        },
        "processing_version": "audit_v1",
    }
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    print("\nFraude par type:\n", per_type)
    fs = per_step[per_step["fraud"] > 0]
    print("\nSteps avec au moins 1 fraude: %d / %d" % (len(fs), len(per_step)))
    print("Fraude cumulee par tranche de 100 steps:")
    print(per_step["fraud"].groupby((per_step.index - 1) // 100 * 100 + 1).sum())

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
