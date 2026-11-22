"""Charge la vue batch MR2 (export HDFS) dans une base SQLite versionnee, lue par le scoring en flux.

Usage : python stream/build_batch_view_db.py [--root .] [--version v1]
Sortie : serving/batch_view_<version>.sqlite   (tables account_view, type_view, meta)
"""
import argparse, csv, datetime, hashlib, os, sqlite3, sys

COLS = ["entity", "as_of", "n_hist", "sum_hist", "mean_hist", "max_hist", "rate", "last_step", "n_w", "sum_w", "version"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load(conn, table, key, path):
    conn.execute("CREATE TABLE %s (%s TEXT PRIMARY KEY, as_of_step INTEGER, n_hist INTEGER, sum_hist REAL, "
                 "mean_hist REAL, max_hist REAL, rate_tc REAL, last_step INTEGER, n_w INTEGER, sum_w REAL, "
                 "version TEXT) WITHOUT ROWID" % (table, key))
    sql = "INSERT INTO %s VALUES (?,?,?,?,?,?,?,?,?,?,?)" % table
    n, buf, as_of, versions = 0, [], set(), set()
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.reader(f):
            if len(r) != len(COLS):
                sys.exit("Ligne invalide dans %s : %r" % (path, r))
            buf.append((r[0], int(r[1]), int(r[2]), float(r[3]), float(r[4]), float(r[5]), float(r[6]),
                        int(r[7]), int(r[8]), float(r[9]), r[10]))
            as_of.add(int(r[1])); versions.add(r[10])
            if len(buf) >= 200_000:
                conn.executemany(sql, buf); n += len(buf); buf = []
    if buf:
        conn.executemany(sql, buf); n += len(buf)
    if len(as_of) != 1 or len(versions) != 1:
        sys.exit("%s : as_of / version non uniformes : %s %s" % (path, as_of, versions))
    return n, as_of.pop(), versions.pop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--version", default="v1")
    a = ap.parse_args()
    exp = os.path.join(a.root, "data", "export")
    out_dir = os.path.join(a.root, "serving")
    os.makedirs(out_dir, exist_ok=True)
    db = os.path.join(out_dir, "batch_view_%s.sqlite" % a.version)
    if os.path.exists(db):
        sys.exit("Refus d'ecraser %s." % db)
    acc_csv, typ_csv = os.path.join(exp, "account_view.csv"), os.path.join(exp, "type_view.csv")
    conn = sqlite3.connect(db)
    n_acc, as_of_a, ver_a = load(conn, "account_view", "account", acc_csv)
    n_typ, as_of_t, ver_t = load(conn, "type_view", "type", typ_csv)
    if (as_of_a, ver_a) != (as_of_t, ver_t):
        sys.exit("Les vues compte et type ne correspondent pas (as_of/version).")
    conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    meta = {"view_version": ver_a, "as_of_step": str(as_of_a), "account_rows": str(n_acc), "type_rows": str(n_typ),
            "built_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "source_account_sha256": sha256(acc_csv), "source_type_sha256": sha256(typ_csv)}
    conn.executemany("INSERT INTO meta VALUES (?,?)", list(meta.items()))
    conn.commit(); conn.close()
    print("Vue batch %s (as_of=%d) : %d comptes, %d types -> %s" % (ver_a, as_of_a, n_acc, n_typ, db))


if __name__ == "__main__":
    main()
