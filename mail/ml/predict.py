"""Classify text locally. Do not load models supplied by mailbox users."""
import logging
from functools import lru_cache

from .text import CATEGORIES, MODEL, prepare

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def load_model():
    if not MODEL.is_file():
        return None
    import joblib

    return joblib.load(MODEL)


@lru_cache(maxsize=1)
def feature_names(vectorizer):
    return vectorizer.get_feature_names_out()


def explain(model, text):
    vectorizer = model["tfidf"]
    classifier = model["classifier"]
    features = vectorizer.transform([text])
    if not features.nnz:
        return {}
    category = str(classifier.predict(features)[0])
    if category not in CATEGORIES:
        raise ValueError("Unsupported classifier label")

    # Compare the top class with its closest competitor, term by term.
    if hasattr(classifier, "coef_"):
        scores = classifier.decision_function(features)[0]
        weights = classifier.coef_
    else:
        scores = classifier.predict_log_proba(features)[0]
        weights = classifier.feature_log_prob_
    second, first = scores.argsort()[-2:]
    columns = features.indices
    contributions = features.data * (weights[first, columns] - weights[second, columns])
    names = feature_names(vectorizer)[columns]
    terms = [str(names[i]) for i in contributions.argsort()[::-1] if contributions[i] > 0]
    return {"category": category, "prediction": category, "signals": terms[:4]}


def classify(subject, body):
    try:
        model = load_model()
        return explain(model, prepare(subject, body)) if model is not None else {}
    except Exception:
        # Mail delivery must remain available even if the local artifact is damaged.
        logger.warning("Mail classification unavailable. Check the model and dependencies.")
        return {}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Explain a GoMail prediction")
    parser.add_argument("subject")
    parser.add_argument("body", nargs="?", default="")
    args = parser.parse_args()
    trained = load_model()
    if trained is None:
        parser.error("Run python -m mail.ml.train first.")
    print(explain(trained, prepare(args.subject, args.body)) or "No known terms")
