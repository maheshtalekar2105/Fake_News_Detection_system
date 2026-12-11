"""Fake News Detection Dashboard — Flask backend."""
import csv, io, json, os, tempfile, time
from pathlib import Path
from flask import Flask, jsonify, render_template, request, Response
from core.predictor import Predictor
from core import db, batch

BASE = Path(__file__).parent
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = None  # no upload size limit
START = time.time()
VERSION = "2.1-unlimited-batch"


@app.after_request
def no_cache(resp):
    # always serve the latest JS/CSS so an old cached dashboard never limits batch size
    resp.headers["Cache-Control"] = "no-store"
    return resp


db.init()
db.init_batch()
predictor = Predictor()
load = lambda n: json.load(open(BASE / "artifacts" / n, encoding="utf-8"))
STATS, METRICS, SAMPLES = load("stats.json"), load("metrics.json"), load("samples.json")


@app.get("/")
def index():
    return render_template("index.html", v=VERSION)


@app.get("/api/health")
def health():
    return jsonify(status="ok", version=VERSION, batch_limit=None, uptime=round(time.time() - START), lemmatizer=predictor.lemmatizer,
                   model=METRICS["best_model"])


@app.get("/api/stats")
def stats():
    return jsonify(STATS)


@app.get("/api/metrics")
def metrics():
    return jsonify(METRICS)


@app.get("/api/samples")
def samples():
    import random
    pick = random.sample(SAMPLES, min(6, len(SAMPLES)))
    return jsonify([{**s, "text": s["text"]} for s in pick])


@app.post("/api/predict")
def predict():
    data = request.get_json(silent=True) or {}
    text, title = (data.get("text") or "").strip(), (data.get("title") or "").strip()
    if len(text.split()) < 5:
        return jsonify(error="Please enter at least 5 words of article text."), 400
    res = predictor.analyze(text, title)
    db.add(title, text, res)
    return jsonify(res)


@app.post("/api/batch")
def batch_start():
    f = request.files.get("file")
    if not f:
        return jsonify(error="No file uploaded."), 400
    fd, path = tempfile.mkstemp(suffix=".csv"); os.close(fd)
    f.save(path)
    try:
        job = batch.start(path, f.filename, predictor)
    except ValueError as e:
        os.remove(path)
        return jsonify(error=str(e)), 400
    return jsonify(job=job, **batch.JOBS[job])


@app.get("/api/batch/<job>")
def batch_status(job):
    st = batch.JOBS.get(job)
    if not st:
        return jsonify(error="Unknown job (the server may have restarted)."), 404
    return jsonify(job=job, **st)


@app.get("/api/batch/<job>/rows")
def batch_rows(job):
    page = max(0, request.args.get("page", 0, type=int))
    size = min(200, max(5, request.args.get("size", 50, type=int)))
    total, rows = db.batch_page(job, page, size, request.args.get("label"))
    return jsonify(total=total, page=page, size=size, rows=rows)


@app.get("/api/batch/<job>/download")
def batch_download(job):
    def gen():
        buf = io.StringIO(); w = csv.writer(buf)
        w.writerow(["row", "title", "snippet", "label", "fake_probability", "confidence", "certainty"])
        yield buf.getvalue()
        for r in db.batch_iter(job):
            buf = io.StringIO(); csv.writer(buf).writerow(list(r)); yield buf.getvalue()
    return Response(gen(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=batch_results_{job}.csv"})


@app.get("/api/history")
def history():
    return jsonify(items=db.recent(), summary=db.summary())


@app.delete("/api/history")
def history_clear():
    db.clear()
    return jsonify(ok=True)


@app.get("/api/history/export")
def history_export():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["time", "title", "snippet", "label", "fake_probability", "confidence", "words", "source"])
    for r in reversed(db.recent(10000)):
        w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["ts"])), r["title"], r["snippet"],
                    r["label"], r["fake_probability"], r["confidence"], r["words"], r["source"]])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=prediction_history.csv"})


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    print(f"\n  Fake News Dashboard running →  http://127.0.0.1:{port}\n")
    app.run(host="127.0.0.1", port=port, debug=False)
