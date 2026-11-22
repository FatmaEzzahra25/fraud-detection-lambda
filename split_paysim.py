"""Split temporel PaySim (par morceaux, compatible Python 32 bits).
Usage: python split_paysim.py <csv> <dossier_sortie> [fin_train=500] [fin_val=600]
  train: step <= fin_train | val: fin_train < step <= fin_val | test: step > fin_val
Ajoute une colonne event_id (numero de ligne d'origine, 1..N) en premiere colonne:
ordre de rejeu stable + identifiant unique pour dedupliquer les alertes.
Produit: train.csv, val.csv, test.csv, split_manifest.json
"""
import sys, os, json, datetime
import pandas as pd

def main(csv_path, out_dir, end_train=500, end_val=600):
    os.makedirs(out_dir, exist_ok=True)
    files = {k: os.path.join(out_dir, k + ".csv") for k in ("train", "val", "test")}
    for p in files.values():
        if os.path.exists(p):
            sys.exit("Refus d'ecraser %s (supprime-le si tu veux regenerer)." % p)
    stats = {k: {"rows": 0, "fraud": 0, "step_min": None, "step_max": None} for k in files}
    first = {k: True for k in files}
    next_id = 1
    last_step = 0
    for chunk in pd.read_csv(csv_path, dtype=str, chunksize=500_000):
        n = len(chunk)
        chunk.insert(0, "event_id", range(next_id, next_id + n))
        next_id += n
        step = chunk["step"].astype(int)
        # le fichier doit etre trie par step (verifie)
        if (step.diff().fillna(0) < 0).any() or step.iloc[0] < last_step:
            sys.exit("Le CSV n'est pas trie par step : arret.")
        last_step = int(step.iloc[-1])
        part = {"train": step <= end_train,
                "val": (step > end_train) & (step <= end_val),
                "test": step > end_val}
        for k, mask in part.items():
            sub = chunk[mask]
            if sub.empty:
                continue
            sub.to_csv(files[k], mode="a", header=first[k], index=False)
            first[k] = False
            s = stats[k]
            s["rows"] += len(sub)
            s["fraud"] += int((sub["isFraud"] == "1").sum())
            smin, smax = int(sub["step"].astype(int).min()), int(sub["step"].astype(int).max())
            s["step_min"] = smin if s["step_min"] is None else min(s["step_min"], smin)
            s["step_max"] = smax if s["step_max"] is None else max(s["step_max"], smax)

    total = sum(s["rows"] for s in stats.values())
    ok_classes = all(s["fraud"] > 0 and s["rows"] - s["fraud"] > 0 for s in stats.values())
    manifest = {
        "source_file": os.path.basename(csv_path),
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "boundaries": {"train": [1, end_train], "val": [end_train + 1, end_val],
                       "test": [end_val + 1, "fin"]},
        "total_rows": total,
        "rows_match_source": total == next_id - 1,
        "both_classes_in_every_split": ok_classes,
        "splits": stats,
        "extra_column": "event_id = numero de ligne d'origine (ordre de rejeu stable)",
        "processing_version": "split_v1",
    }
    with open(os.path.join(out_dir, "split_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    main(a[0], a[1], int(a[2]) if len(a) > 2 else 500, int(a[3]) if len(a) > 3 else 600)
