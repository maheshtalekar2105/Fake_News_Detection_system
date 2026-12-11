import sqlite3, time
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "history.db"


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS history(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, title TEXT, snippet TEXT,
            label TEXT, fake_probability REAL, confidence REAL, words INTEGER, source TEXT)""")


def add(title, text, r, source="single"):
    with conn() as c:
        c.execute("INSERT INTO history(ts,title,snippet,label,fake_probability,confidence,words,source) VALUES(?,?,?,?,?,?,?,?)",
                  (time.time(), title or "", " ".join(text.split())[:220], r["label"], r["fake_probability"],
                   r["confidence"], r.get("word_count", len(text.split())), source))


def add_many(rows):
    with conn() as c:
        c.executemany("INSERT INTO history(ts,title,snippet,label,fake_probability,confidence,words,source) VALUES(?,?,?,?,?,?,?,?)", rows)


def recent(limit=200):
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,))]


def summary():
    with conn() as c:
        tot = c.execute("SELECT COUNT(*) n, SUM(label='Fake') f, SUM(label='Real') r, AVG(confidence) a FROM history").fetchone()
        day = [dict(r) for r in c.execute(
            "SELECT date(ts,'unixepoch','localtime') d, SUM(label='Fake') fake, SUM(label='Real') real FROM history GROUP BY d ORDER BY d DESC LIMIT 14")]
    return {"total": tot["n"] or 0, "fake": tot["f"] or 0, "real": tot["r"] or 0,
            "avg_confidence": round(tot["a"] or 0, 4), "daily": day[::-1]}


def clear():
    with conn() as c:
        c.execute("DELETE FROM history")


# ---------- batch results (unlimited rows, stored on disk, paginated) ----------
def init_batch():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS batch_results(
            job TEXT, row INTEGER, title TEXT, snippet TEXT, label TEXT,
            fake_probability REAL, confidence REAL, band TEXT)""")
        c.execute("CREATE INDEX IF NOT EXISTS ix_batch ON batch_results(job,row)")
        c.execute("CREATE TABLE IF NOT EXISTS batch_jobs(job TEXT PRIMARY KEY, ts REAL, filename TEXT)")
        # housekeeping: drop jobs older than 24h
        old = [r[0] for r in c.execute("SELECT job FROM batch_jobs WHERE ts < ?", (time.time() - 86400,))]
        for j in old:
            c.execute("DELETE FROM batch_results WHERE job=?", (j,))
            c.execute("DELETE FROM batch_jobs WHERE job=?", (j,))


def batch_register(job, filename):
    with conn() as c:
        c.execute("INSERT INTO batch_jobs VALUES(?,?,?)", (job, time.time(), filename))


def batch_add(job, rows):
    with conn() as c:
        c.executemany("INSERT INTO batch_results VALUES(?,?,?,?,?,?,?,?)", [(job, *r) for r in rows])


def batch_page(job, page, size, label=None):
    q, args = "FROM batch_results WHERE job=?", [job]
    if label in ("Fake", "Real"):
        q += " AND label=?"; args.append(label)
    with conn() as c:
        total = c.execute("SELECT COUNT(*) " + q, args).fetchone()[0]
        rows = [dict(r) for r in c.execute(
            "SELECT row,title,snippet,label,fake_probability,confidence,band " + q + " ORDER BY row LIMIT ? OFFSET ?",
            args + [size, page * size])]
    return total, rows


def batch_iter(job):
    with conn() as c:
        yield from c.execute("SELECT row,title,snippet,label,fake_probability,confidence,band "
                             "FROM batch_results WHERE job=? ORDER BY row", (job,))
