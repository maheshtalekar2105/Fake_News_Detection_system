"""Text preprocessing that mirrors the notebook pipeline
(lowercase -> letters only -> stop-word removal -> lemmatisation)."""
import re

try:
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
    _SW = set(ENGLISH_STOP_WORDS)
except Exception:  # pragma: no cover
    _SW = set()

_lemmatizer = None
_nltk_ok = False
try:
    import nltk
    from nltk.corpus import stopwords
    from nltk.stem import WordNetLemmatizer
    try:
        _SW = set(stopwords.words("english"))
    except LookupError:
        nltk.download("stopwords", quiet=True)
        try:
            _SW = set(stopwords.words("english"))
        except Exception:
            pass
    try:
        _lemmatizer = WordNetLemmatizer()
        _lemmatizer.lemmatize("tests")
        _nltk_ok = True
    except LookupError:
        nltk.download("wordnet", quiet=True)
        nltk.download("omw-1.4", quiet=True)
        try:
            _lemmatizer = WordNetLemmatizer()
            _lemmatizer.lemmatize("tests")
            _nltk_ok = True
        except Exception:
            _lemmatizer = None
except Exception:
    _lemmatizer = None

_NON_ALPHA = re.compile(r"[^a-z\s]")


def preprocess(text: str) -> str:
    text = _NON_ALPHA.sub(" ", str(text).lower())
    toks = [w for w in text.split() if w not in _SW]
    if _lemmatizer is not None:
        toks = [_lemmatizer.lemmatize(w) for w in toks]
    return " ".join(w for w in toks if len(w) > 1)


def uses_lemmatizer() -> bool:
    return _lemmatizer is not None
