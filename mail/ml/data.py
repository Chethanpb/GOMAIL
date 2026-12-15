"""Read public corpora without extracting files or running dataset code."""
import hashlib
import json
import re
import tarfile
from email import policy
from email.parser import BytesParser
from html import unescape
from urllib.request import urlopen

from .text import ROOT, prepare

DATA = ROOT / "ml_data"
APACHE = "https://spamassassin.apache.org/old/publiccorpus/"
IMNIM = "https://huggingface.co/datasets/imnim/multiclass-email-classification/resolve/main/email_dataset.json"
HASHES = {
    "20030228_easy_ham.tar.bz2": "2b7b65904bcfcc31d2b5f51946f2d261370b257402cbbd62930b46ab83367438",
    "20030228_hard_ham.tar.bz2": "ce2ce67880643dbde65ea7f85bffbfe4417349c4bd80b6b0de56262ae6b0a9c9",
    "20030228_spam.tar.bz2": "c08debc32413804949a866be45ef78195cec2cbafd1da744ed76cdb860589743",
    "20050311_spam_2.tar.bz2": "44280a0e28bf7645b2279e8e42659271ad82c6f40bf8d364dbda7f1df344a765",
    "emails.json": "1093f1a3191e52b715ae728609b2e15bac71ba2573814a968856c43b009a0b30",
}


def verified(name):
    path = DATA / name
    if not path.exists():
        DATA.mkdir(exist_ok=True)
        with urlopen(IMNIM if name == "emails.json" else APACHE + name, timeout=90) as response:
            data = response.read()
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError(f"Unexpected dataset checksum for {name}. Review the source before training.")
    if not path.exists():
        path.write_bytes(data)
    return path


def messages():
    for name in HASHES:
        path = verified(name)
        if name == "emails.json":
            for row in json.loads(path.read_text(encoding="utf8")):
                promo = {"Promotions", "Newsletters"}.intersection(row["labels"])
                yield row["subject"], row["body"], "promotions" if promo else "primary"
            continue

        with tarfile.open(path, "r:bz2") as archive:
            for member in archive:
                if not member.isfile() or not re.match(r"\d+\.", member.name.split("/")[-1]):
                    continue
                msg = BytesParser(policy=policy.default).parsebytes(archive.extractfile(member).read())
                part = msg.get_body(preferencelist=("plain", "html"))
                body = ""
                if part:
                    try:
                        body = part.get_content()
                    except (LookupError, UnicodeError):
                        body = (part.get_payload(decode=True) or b"").decode("utf8", "replace")
                    if part.get_content_subtype() == "html":
                        body = unescape(re.sub("<[^>]+>", " ", body))
                yield str(msg.get("subject", "")), body, "spam" if "spam" in name else "primary"


def dataset(rows):
    unique = {}
    for subject, body, label in rows:
        text = prepare(subject, body)
        if not text:
            continue
        group = prepare(re.sub(r"^(\s*(re|fw|fwd):\s*)+", "", subject, flags=re.I), "") or text
        if text in unique and unique[text][0] != label:
            unique[text] = (None, group)
        else:
            unique[text] = (label, group)
    return [(t, label, g) for t, (label, g) in unique.items() if label]
