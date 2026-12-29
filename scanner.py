"""Scan a single link or a whole SMS / email."""
import re

from detector import analyze, grade
from intel import live_checks

LINK = re.compile(
    r"(?:https?://|www\.)[^\s<>\"']+"
    r"|(?<![@\w.-])(?:[\w-]+\.)+[a-z]{2,}(?![\w@.-])(?:/[^\s<>\"']*)?",
    re.I,
)
CUES = {
    "Creates urgency": r"urgent|immediately|within 24|expires?|suspended|blocked",
    "Asks for secrets": r"\botp\b|password|\bpin\b|cvv|card number",
    "Promises money or prizes": r"winner|lottery|prize|reward|cashback|refund",
    "Mentions identity checks": r"\bkyc\b|verify your|aadhaar|pan card",
}


def scan(text, live=False):
    text = (text or "").strip()
    if not text or len(text) > 5000:
        raise ValueError("Paste a link or message of up to 5000 characters.")
    single = not re.search(r"\s", text)
    found = (
        [text]
        if single
        else list(
            dict.fromkeys(
                m.rstrip(".,;:!?)") for m in LINK.findall(text)
            )
        )
    )
    links = []
    for i, link in enumerate(found[:10]):
        try:
            r = analyze(link)
        except ValueError:
            if single:
                raise
            continue
        r["facts"] = []
        if live and i < 3:
            r["facts"], extra = live_checks(r)
            r["findings"] = r["findings"] + extra
            r.update(grade(r["findings"]))
        links.append(r)
    cues = (
        [] if single else [name for name, rx in CUES.items() if re.search(rx, text, re.I)]
    )
    top = max((r["score"] for r in links), default=0)
    total = grade([{"points": top}, {"points": 15 * len(cues)}])
    return {**total, "links": links, "cues": cues, "skipped": max(len(found) - 10, 0)}