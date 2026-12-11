# FakeNews AI — Fake News Detection Dashboard

Flask backend + single-page dashboard built on your trained model
(Passive-Aggressive classifier, TF-IDF 1–2 grams, 20k features, 99.85% test accuracy).

## Run it
**Windows:** double-click `run.bat`
**Mac / Linux:** `./run.sh`
**Manually:**
```
pip install -r requirements.txt
python app.py
```
Then open http://127.0.0.1:5000  (set `PORT=8000` to change the port).

Requires Python 3.9+. The first run downloads small NLTK data (stopwords, wordnet) for lemmatisation;
if that is unavailable the app still works with a built-in stop-word list (slightly lower fidelity).

## Pages
- **Overview** – dataset KPIs, class balance, subjects, timeline, length distribution, top words
- **Analyze Article** – verdict, probability gauge, influential terms, colour-annotated text, sample articles
- **Batch Analysis** – upload a CSV (`text`, optional `title`; no row limit) and download results
- **Model Performance** – metrics, confusion matrix, ROC curve, comparison of 4 models
- **History** – every analysis saved to SQLite (`history.db`), chart, CSV export, clear

## API
`POST /api/predict {title,text}` · `POST /api/batch` (multipart `file`) · `GET /api/stats` ·
`GET /api/metrics` · `GET /api/history` · `DELETE /api/history` · `GET /api/history/export` · `GET /api/health`

## Layout
```
app.py              Flask routes
core/               preprocessing, predictor (+explanations), SQLite history
models/             model.pkl + vectorizer.pkl (+ comparison models)
artifacts/          precomputed stats / metrics / sample articles
static/, templates/ dashboard UI (Chart.js bundled, works offline)
build_artifacts.py  regenerate artifacts from your original dataset folder
```

## Notes
- The dataset's real news often contains "(Reuters)" bylines, which the model learns as a strong signal. Expect
  lower accuracy on articles from other sources.
- The confidence % is a squashed decision margin (this model type has no true probabilities).
