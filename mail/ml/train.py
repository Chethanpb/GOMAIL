"""Run with python -m mail.ml.train from the repository root."""
import json
from collections import Counter

import joblib
import numpy as np
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold, cross_val_score
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits

from .chart import render
from .data import dataset, messages
from .text import CATEGORIES, MODEL

SEED = 42


def pipeline(estimator):
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True,
                                  min_df=2, max_df=0.98, max_features=45000)),
        ("classifier", estimator),
    ])


def folds(n):
    return StratifiedGroupKFold(n_splits=n, shuffle=True, random_state=SEED)


def train():
    x, y, groups = map(np.array, zip(*dataset(messages())))
    dev, test = next(folds(5).split(x, y, groups))
    assert set(groups[dev]).isdisjoint(groups[test])
    candidates = {
        "Majority baseline": DummyClassifier(strategy="most_frequent"),
        "Complement NB": ComplementNB(alpha=0.2),
        "Logistic regression": LogisticRegression(class_weight="balanced", max_iter=500),
        "Linear SVM": LinearSVC(class_weight="balanced", random_state=SEED),
    }
    scores = {}
    splits = list(folds(4).split(x[dev], y[dev], groups[dev]))
    for name, estimator in candidates.items():
        values = cross_val_score(pipeline(estimator), x[dev], y[dev], cv=splits, scoring="f1_macro")
        scores[name] = {"mean": float(values.mean()), "std": float(values.std()), "folds": values.tolist()}
        print(name, scores[name]["mean"], flush=True)

    best = max(scores, key=lambda name: scores[name]["mean"])
    if best == "Majority baseline":
        raise RuntimeError("No model improves on the baseline.")
    model = pipeline(candidates[best]).fit(x[dev], y[dev])
    predictions = model.predict(x[test])
    report = {
        "sklearn": sklearn.__version__, "seed": SEED,
        "development": dict(Counter(y[dev].tolist())), "test": dict(Counter(y[test].tolist())),
        "cv_macro_f1": scores, "winner": best,
        "features": len(model["tfidf"].vocabulary_),
        "test_metrics": classification_report(y[test], predictions, labels=CATEGORIES, output_dict=True),
        "matrix_order": CATEGORIES,
        "confusion_matrix": confusion_matrix(y[test], predictions, labels=CATEGORIES).tolist(),
    }
    print(json.dumps(report, indent=2))
    MODEL.parent.mkdir(exist_ok=True)
    temp = MODEL.with_suffix(".tmp")
    joblib.dump(model, temp, compress=3)
    temp.replace(MODEL)
    (MODEL.parent / "ml_results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    render(report)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        train()
