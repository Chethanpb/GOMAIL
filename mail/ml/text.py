import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "ml_artifacts" / "classifier.joblib"
CATEGORIES = ("primary", "promotions", "spam")


def prepare(subject, body):
    text = f"{subject} {body[:12000]}".lower()
    text = re.sub(r"(?:https?://|www\.)\S+", " url ", text)
    text = re.sub(r"\S+@\S+", " address ", text)
    text = re.sub(r"\d+", " number ", text)
    return " ".join(re.findall(r"[^\W_]+", text))
