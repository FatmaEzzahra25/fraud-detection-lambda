"""Branche rapide : consomme les evenements rejoues par Kafka, les score avec la vue batch gelee,
ecrit les resultats dans SQLite (service.sqlite).

- sans doublon : cle primaire event_id + INSERT OR IGNORE (un consommateur relance ne duplique pas les alertes)
- evenements invalides (JSON casse, champ manquant, step <= as_of...) -> table dead_letter, jamais perdus en silence
- offsets valides APRES l'ecriture en base (at-least-once + deduplication = effet exactement-une-fois)
- latence = instant du scoring - instant de publication (rejeu SIMULE, pas du temps reel bancaire)

Usage : python stream/consumer_scoring.py --run run1 [--group p02-scoring-run1] [--topic p02-replay]
"""
import argparse, json, os, sqlite3, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from scorer import Scorer, validate_event   # noqa: E402

SCHEMA = """
CREATE TABLE IF NOT EXISTS scored (
  event_id INTEGER PRIMARY KEY, step INTEGER, type TEXT, amount REAL, account TEXT,
  has_account_profile INTEGER, view_version TEXT, as_of_step INTEGER, model_version TEXT,
  rule_score REAL, rule_alert INTEGER, lr_score REAL, lr_alert INTEGER, rf_score REAL, rf_alert INTEGER,
  alert INTEGER, reason TEXT, produced_ts_ms REAL, consumed_ts_ms REAL, scored_ts_ms REAL, latency_ms REAL);
CREATE TABLE IF NOT EXISTS dead_letter (
  id INTEGER PRIMARY KEY AUTOINCREMENT, topic TEXT, partition_ INTEGER, offset_ INTEGER,
  reason TEXT, payload TEXT, ts_ms REAL);
CREATE TABLE IF NOT EXISTS run_meta (key TEXT PRIMARY KEY, value TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS dl_pos ON dead_letter(topic, partition_, offset_);
"""
COLS = ["event_id", "step", "type", "amount", "account", "has_account_profile", "view_version", "as_of_step",
        "model_version", "rule_score", "rule_alert", "lr_score", "lr_alert", "rf_score", "rf_alert", "alert",
        "reason", "produced_ts_ms", "consumed_ts_ms", "scored_ts_ms", "latency_ms"]


def init_db(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def process_messages(scorer, conn, msgs, consumed_ms=None):
    """msgs : liste de dicts {topic, partition, offset, value(bytes)}. Cœur testable sans Kafka.
    Renvoie un dict de compteurs."""
    consumed_ms = consumed_ms if consumed_ms is not None else time.time() * 1000
    stats = {"received": len(msgs), "scored": 0, "duplicates": 0, "invalid": 0}
    valid, seen = [], set()
    for m in msgs:
        reason, ev = None, None
        try:
            ev = json.loads(m["value"].decode("utf-8"))
            reason = validate_event(ev)
            if reason is None and int(ev["step"]) <= scorer.as_of:
                reason = "step_not_after_view_as_of(%d)" % scorer.as_of
        except Exception as e:                                   # JSON casse, octets invalides...
            reason = "unparsable:%s" % type(e).__name__
        if reason is not None:
            stats["invalid"] += 1
            conn.execute("INSERT OR IGNORE INTO dead_letter (topic, partition_, offset_, reason, payload, ts_ms) VALUES (?,?,?,?,?,?)",
                         (m.get("topic"), m.get("partition"), m.get("offset"), reason,
                          (m["value"] or b"")[:500].decode("utf-8", "replace"), consumed_ms))
            continue
        eid = int(ev["event_id"])
        if eid in seen:                                          # doublon dans le meme lot
            stats["duplicates"] += 1
            continue
        seen.add(eid)
        ev["_produced"] = ev.get("produced_ts_ms")
        valid.append(ev)

    rows = scorer.score_events(valid)
    scored_ms = time.time() * 1000
    before = conn.total_changes
    batch = []
    for r, ev in zip(rows, valid):
        prod = ev["_produced"]
        r.update({"produced_ts_ms": prod, "consumed_ts_ms": consumed_ms, "scored_ts_ms": scored_ms,
                  "latency_ms": (scored_ms - prod) if prod is not None else None})
        batch.append(tuple(r[c] for c in COLS))
    conn.executemany("INSERT OR IGNORE INTO scored (%s) VALUES (%s)" % (",".join(COLS), ",".join("?" * len(COLS))), batch)
    inserted = conn.total_changes - before
    stats["scored"] = inserted
    stats["duplicates"] += len(batch) - inserted                 # deja en base (rejeu / consommateur relance)
    conn.commit()
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--run", default="run1")
    ap.add_argument("--bootstrap", default="localhost:9092")
    ap.add_argument("--topic", default="p02-replay")
    ap.add_argument("--group", default=None, help="defaut : p02-scoring-<run>")
    ap.add_argument("--version", default="v1")
    ap.add_argument("--db", default=None, help="defaut : serving/service_<run>.sqlite")
    ap.add_argument("--max-batch", type=int, default=200, help="1 = strictement evenement par evenement")
    ap.add_argument("--idle-seconds", type=float, default=10.0, help="arret apres ce delai sans message")
    ap.add_argument("--startup-timeout", type=float, default=60.0)
    ap.add_argument("--max-events", type=int, default=0)
    a = ap.parse_args()

    from confluent_kafka import Consumer, KafkaError           # import tardif : le coeur reste testable sans Kafka
    scorer = Scorer(a.root, a.version)
    db = a.db or os.path.join(a.root, "serving", "service_%s.sqlite" % a.run)
    conn = init_db(db)
    c = Consumer({"bootstrap.servers": a.bootstrap, "group.id": a.group or ("p02-scoring-" + a.run),
                  "auto.offset.reset": "earliest", "enable.auto.commit": False})
    c.subscribe([a.topic])
    print("Consommateur pret : topic=%s vue=%s (as_of=%d) modele=%s -> %s" % (
        a.topic, scorer.view_version, scorer.as_of, scorer.model_version, db))

    tot = {"received": 0, "scored": 0, "duplicates": 0, "invalid": 0}
    t_start, t_first, t_last = time.time(), None, None
    try:
        while True:
            msgs = c.consume(num_messages=a.max_batch, timeout=1.0)
            now = time.time()
            batch = []
            for m in msgs:
                if m.error():
                    if m.error().code() != KafkaError._PARTITION_EOF:
                        print("Erreur Kafka :", m.error())
                    continue
                batch.append({"topic": m.topic(), "partition": m.partition(), "offset": m.offset(), "value": m.value()})
            if batch:
                if t_first is None:
                    t_first = now
                t_last = now
                st = process_messages(scorer, conn, batch, consumed_ms=now * 1000)
                c.commit(asynchronous=False)                    # offsets valides apres l'ecriture SQLite
                for k in tot:
                    tot[k] += st[k]
                if tot["received"] % 5000 < len(batch):
                    print("  recus=%d scores=%d doublons=%d invalides=%d" % (tot["received"], tot["scored"], tot["duplicates"], tot["invalid"]))
                if a.max_events and tot["received"] >= a.max_events:
                    break
            else:
                if t_first is None and now - t_start > a.startup_timeout:
                    print("Aucun message recu apres %.0f s : arret." % a.startup_timeout); break
                if t_last is not None and now - t_last > a.idle_seconds:
                    break
    finally:
        c.close()
    dur = (t_last - t_first) if (t_first and t_last and t_last > t_first) else 0.0
    meta = dict(tot, duration_s=round(dur, 2), throughput_eps=round(tot["received"] / dur, 1) if dur else 0,
                topic=a.topic, group=a.group or ("p02-scoring-" + a.run), max_batch=a.max_batch,
                view_version=scorer.view_version, as_of_step=scorer.as_of, model_version=scorer.model_version)
    conn.executemany("INSERT OR REPLACE INTO run_meta VALUES (?,?)", [(k, str(v)) for k, v in meta.items()])
    conn.commit(); conn.close()
    print("Termine :", json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
