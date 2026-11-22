"""Rejoue la periode de TEST (steps > as_of) vers Kafka, dans l'ordre de simulation (event_id croissant).

Seuls step, type, amount, nameOrig, event_id sont publies : ni isFraud, ni soldes, ni isFlaggedFraud.
Usage : python stream/producer_replay.py [--topic p02-replay] [--limit 0] [--rate 0] [--from-step 601]
"""
import argparse, datetime, json, os, sys, time

import pandas as pd


def iter_events(test_csv, as_of, from_step=None, to_step=None, limit=0):
    last_step, n = 0, 0
    for ch in pd.read_csv(test_csv, usecols=["event_id", "step", "type", "amount", "nameOrig"],
                          dtype={"nameOrig": str, "type": str}, chunksize=100_000):
        for r in ch.itertuples(index=False):
            if r.step <= as_of:
                raise SystemExit("event %d : step %d <= as_of %d (donnee d'historique, pas de rejeu)" % (r.event_id, r.step, as_of))
            if r.step < last_step:
                raise SystemExit("fichier non ordonne par step")
            last_step = r.step
            if from_step is not None and r.step < from_step:
                continue
            if to_step is not None and r.step > to_step:
                return
            yield {"event_id": int(r.event_id), "step": int(r.step), "type": r.type,
                   "amount": float(r.amount), "nameOrig": r.nameOrig}
            n += 1
            if limit and n >= limit:
                return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--bootstrap", default="localhost:9092")
    ap.add_argument("--topic", default="p02-replay")
    ap.add_argument("--as-of", type=int, default=500)
    ap.add_argument("--from-step", type=int, default=None)
    ap.add_argument("--to-step", type=int, default=None)
    ap.add_argument("--limit", type=int, default=0, help="0 = tout")
    ap.add_argument("--rate", type=float, default=0.0, help="evenements/s (0 = le plus vite possible)")
    ap.add_argument("--run", default="run1")
    a = ap.parse_args()

    from confluent_kafka import Producer
    test_csv = os.path.join(a.root, "data", "split", "test.csv")
    p = Producer({"bootstrap.servers": a.bootstrap, "enable.idempotence": True, "linger.ms": 5})
    errors = []

    def on_delivery(err, msg):
        if err is not None:
            errors.append(str(err))

    t0, n, first_id, last_id, smin, smax = time.time(), 0, None, None, None, None
    for ev in iter_events(test_csv, a.as_of, a.from_step, a.to_step, a.limit):
        ev["produced_ts_ms"] = time.time() * 1000
        payload = json.dumps(ev, separators=(",", ":")).encode("utf-8")
        while True:
            try:
                p.produce(a.topic, key=str(ev["event_id"]), value=payload, on_delivery=on_delivery)
                break
            except BufferError:
                p.poll(0.2)
        p.poll(0)
        n += 1
        first_id = ev["event_id"] if first_id is None else first_id
        last_id = ev["event_id"]
        smin = ev["step"] if smin is None else smin
        smax = ev["step"]
        if a.rate > 0:
            delay = t0 + n / a.rate - time.time()
            if delay > 0:
                time.sleep(delay)
        if n % 20000 == 0:
            print("  publies :", n)
    p.flush()
    dur = time.time() - t0
    meta = {"run": a.run, "topic": a.topic, "published": n, "delivery_errors": len(errors),
            "first_event_id": first_id, "last_event_id": last_id, "step_min": smin, "step_max": smax,
            "rate_target_eps": a.rate, "duration_s": round(dur, 2), "effective_eps": round(n / dur, 1) if dur else 0,
            "source": "data/split/test.csv", "published_fields": ["event_id", "step", "type", "amount", "nameOrig", "produced_ts_ms"],
            "finished_at": datetime.datetime.now().isoformat(timespec="seconds")}
    os.makedirs(os.path.join(a.root, "serving"), exist_ok=True)
    with open(os.path.join(a.root, "serving", "replay_%s.json" % a.run), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(json.dumps(meta, indent=2))
    if errors:
        sys.exit("Erreurs de livraison : %s" % errors[:3])


if __name__ == "__main__":
    main()
