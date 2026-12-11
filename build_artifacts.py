"""Pre-computes dashboard statistics + model metrics from the original project.
Usage:  python build_artifacts.py "<path to 'Untitled Folder'>"
(The dashboard ships with these artifacts already built; re-run only to refresh.)"""
import sys, json, warnings, re
from pathlib import Path
import numpy as np, pandas as pd, joblib, scipy.sparse as sp
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
                             confusion_matrix, roc_curve, auc)
from sklearn.feature_extraction.text import CountVectorizer
warnings.filterwarnings("ignore")

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
OUT = Path(__file__).parent / "artifacts"; OUT.mkdir(exist_ok=True)
MODELS = Path(__file__).parent / "models"

# ---------- dataset statistics ----------
raw = pd.read_csv(SRC / "fake_real_news.csv")
proc = pd.read_csv(SRC / "data/processed/fake_news_nlp_processed.csv",
                   usecols=["target", "processed_text", "original_word_count"])
raw["words"] = raw["text"].fillna("").str.split().str.len()
raw["dt"] = pd.to_datetime(raw["date"].astype(str).str.strip(), errors="coerce", format="mixed")
ok = raw.dropna(subset=["dt"])
ok["month"] = ok["dt"].dt.to_period("M").astype(str)
tl = ok.groupby(["month", "target"]).size().unstack(fill_value=0).sort_index()
tl = tl[(tl.index >= "2015-01") & (tl.index <= "2018-12")]

bins = [0, 100, 200, 300, 400, 500, 600, 800, 1000, 1500, 100000]
labels = ["<100", "100-200", "200-300", "300-400", "400-500", "500-600", "600-800", "800-1k", "1k-1.5k", ">1.5k"]
raw["wb"] = pd.cut(raw["words"], bins=bins, labels=labels, right=False)
wh = raw.groupby(["wb", "target"]).size().unstack(fill_value=0).reindex(labels)

subj = raw.groupby(["subject", "target"]).size().unstack(fill_value=0)

def top_words(t, n=15):
    cv = CountVectorizer(max_features=3000, stop_words="english")
    X = cv.fit_transform(proc.loc[proc.target == t, "processed_text"].fillna(""))
    c = np.asarray(X.sum(axis=0)).ravel(); idx = c.argsort()[::-1][:n]
    f = np.array(cv.get_feature_names_out())
    return [{"word": f[i], "count": int(c[i])} for i in idx]

stats = {
    "total": int(len(raw)), "fake": int((raw.target == 1).sum()), "real": int((raw.target == 0).sum()),
    "avg_words_fake": round(float(raw[raw.target == 1].words.mean()), 1),
    "avg_words_real": round(float(raw[raw.target == 0].words.mean()), 1),
    "subjects": {s: {"fake": int(r.get(1, 0)), "real": int(r.get(0, 0))} for s, r in subj.iterrows()},
    "timeline": {"labels": list(tl.index), "fake": [int(x) for x in tl.get(1, [])], "real": [int(x) for x in tl.get(0, [])]},
    "word_hist": {"labels": labels, "fake": [int(x) for x in wh[1]], "real": [int(x) for x in wh[0]]},
    "top_words": {"fake": top_words(1), "real": top_words(0)},
}
json.dump(stats, open(OUT / "stats.json", "w"))

# ---------- model metrics ----------
Xt = sp.load_npz(SRC / "data/phase6_features/X_test_tfidf.npz"); yt = np.load(SRC / "data/phase6_features/y_test.npy")
names = {"passive_aggressive": "Passive Aggressive", "linearsvc": "Linear SVC",
         "logistic_regression": "Logistic Regression", "multinomial_naive_bayes": "Multinomial NB"}
comp = []
for k, nm in names.items():
    m = joblib.load(MODELS / f"cmp_{k}.pkl"); p = m.predict(Xt)
    comp.append({"name": nm, "accuracy": accuracy_score(yt, p), "precision": precision_score(yt, p),
                 "recall": recall_score(yt, p), "f1": f1_score(yt, p)})
best = joblib.load(MODELS / "model.pkl"); s = best.decision_function(Xt); p = (s > 0).astype(int)
fpr, tpr, _ = roc_curve(yt, s); step = max(1, len(fpr) // 120)
metrics = {
    "best_model": "Passive Aggressive Classifier (TF-IDF 1-2 grams, 20k features)",
    "test_size": int(len(yt)), "accuracy": accuracy_score(yt, p), "precision": precision_score(yt, p),
    "recall": recall_score(yt, p), "f1": f1_score(yt, p), "auc": float(auc(fpr, tpr)),
    "confusion": confusion_matrix(yt, p).tolist(),
    "roc": {"fpr": [round(float(x), 4) for x in fpr[::step]], "tpr": [round(float(x), 4) for x in tpr[::step]]},
    "comparison": comp,
}
json.dump(metrics, open(OUT / "metrics.json", "w"), default=float)

# ---------- sample articles for quick demo ----------
rs = raw.dropna(subset=["text"]); rs = rs[rs.words.between(80, 600)]
samp = pd.concat([rs[rs.target == 1].sample(30, random_state=7), rs[rs.target == 0].sample(30, random_state=7)])
json.dump([{"title": r.title, "text": r.text[:3500], "subject": r.subject, "label": "Fake" if r.target == 1 else "Real"}
           for r in samp.itertuples()], open(OUT / "samples.json", "w"))
print("done", stats["total"], metrics["accuracy"], metrics["auc"])
