import math, re
from pathlib import Path
import joblib, numpy as np
from .preprocess import preprocess, uses_lemmatizer

MODELS = Path(__file__).resolve().parent.parent / "models"
_WORD = re.compile(r"[A-Za-z]+|[^A-Za-z]+")


class Predictor:
    def __init__(self):
        self.model = joblib.load(MODELS / "model.pkl")
        self.vec = joblib.load(MODELS / "vectorizer.pkl")
        self.features = np.array(self.vec.get_feature_names_out())
        self.coef = self.model.coef_.ravel()
        self.vocab = self.vec.vocabulary_
        self.lemmatizer = uses_lemmatizer()

    @staticmethod
    def _confidence(margin: float) -> float:
        # PassiveAggressive has no probabilities; squash the margin into (0,1).
        return 1.0 / (1.0 + math.exp(-2.5 * margin))

    def _verdict(self, margin):
        p_fake = self._confidence(margin)
        label = "Fake" if margin > 0 else "Real"
        conf = p_fake if label == "Fake" else 1 - p_fake
        band = "High" if conf >= 0.9 else "Medium" if conf >= 0.7 else "Low"
        return label, p_fake, conf, band

    def predict_many(self, texts):
        clean = [preprocess(t) for t in texts]
        X = self.vec.transform(clean)
        margins = self.model.decision_function(X)
        out = []
        for m in np.atleast_1d(margins):
            label, p_fake, conf, band = self._verdict(float(m))
            out.append({"label": label, "fake_probability": round(p_fake, 4), "confidence": round(conf, 4),
                        "confidence_band": band, "margin": round(float(m), 4)})
        return out

    def analyze(self, text, title=""):
        clean = preprocess(text)
        X = self.vec.transform([clean])
        margin = float(self.model.decision_function(X)[0])
        label, p_fake, conf, band = self._verdict(margin)
        row = X.tocoo()
        contrib = [(int(j), float(v) * float(self.coef[j])) for j, v in zip(row.col, row.data)]
        contrib.sort(key=lambda x: x[1])
        to_item = lambda t: {"term": str(self.features[t[0]]), "weight": round(t[1], 4)}
        toward_real = [to_item(t) for t in contrib[:10] if t[1] < 0]
        toward_fake = [to_item(t) for t in contrib[::-1][:10] if t[1] > 0]

        # word-level highlights on the original text (unigrams only)
        uni = {self.features[j]: w for j, w in contrib if " " not in self.features[j]}
        tokens = []
        for piece in _WORD.findall(text[:6000]):
            if piece[0].isalpha():
                key = preprocess(piece)
                w = uni.get(key, 0.0) if key else 0.0
                tokens.append([piece, round(w, 4)])
            else:
                tokens.append([piece, 0])
        words = len(text.split())
        warnings = []
        if words < 40:
            warnings.append("Very short text — the model was trained on full articles, so reliability is lower.")
        if X.nnz < 5:
            warnings.append("Few recognised vocabulary terms were found in this text.")
        return {
            "label": label, "fake_probability": round(p_fake, 4), "confidence": round(conf, 4),
            "confidence_band": band, "margin": round(margin, 4), "word_count": words,
            "known_terms": int(X.nnz), "toward_fake": toward_fake, "toward_real": toward_real,
            "tokens": tokens, "warnings": warnings, "title": title,
        }
