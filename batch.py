"""Background batch processing — no row limit. Streams the CSV in chunks."""
import csv, sys, threading, uuid, tempfile, os
from . import db

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
CHUNK = 1000
JOBS = {}


def _find_cols(header):
    cols = {c.lower().strip(): c for c in header if c}
    t = next((cols[k] for k in ("text", "content", "article", "body") if k in cols), None)
    return t, cols.get("title")


def start(path, filename, predictor):
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        header = next(csv.reader(f), None)
        if not header:
            raise ValueError("CSV is empty.")
        tcol, ncol = _find_cols(header)
        if not tcol:
            raise ValueError("CSV needs a 'text' column (also accepted: content, article, body).")
        total = sum(1 for _ in csv.reader(f))
    if total == 0:
        raise ValueError("CSV has a header but no rows.")
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"status": "running", "processed": 0, "total": total, "fake": 0, "real": 0,
                 "filename": filename, "error": None}
    db.batch_register(job, filename)
    threading.Thread(target=_run, args=(job, path, tcol, ncol, predictor), daemon=True).start()
    return job


def _flush(job, buf, predictor, rownum):
    preds = predictor.predict_many([b[1] for b in buf])
    rows = []
    st = JOBS[job]
    for (title, text), p in zip(buf, preds):
        rownum += 1
        rows.append((rownum, title[:200], " ".join(text.split())[:160], p["label"],
                     p["fake_probability"], p["confidence"], p["confidence_band"]))
        st["fake" if p["label"] == "Fake" else "real"] += 1
    db.batch_add(job, rows)
    st["processed"] += len(rows)
    return rownum


def _run(job, path, tcol, ncol, predictor):
    st = JOBS[job]
    try:
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
            buf, n = [], 0
            for r in csv.DictReader(f):
                buf.append(((r.get(ncol) or "") if ncol else "", r.get(tcol) or ""))
                if len(buf) >= CHUNK:
                    n = _flush(job, buf, predictor, n); buf = []
            if buf:
                _flush(job, buf, predictor, n)
        st["status"] = "done"
    except Exception as e:  # pragma: no cover
        st["status"], st["error"] = "error", str(e)
    finally:
        try: os.remove(path)
        except OSError: pass
