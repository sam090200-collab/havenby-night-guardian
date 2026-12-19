"""Redact identifying text before anything leaves the sandbox for the model API.

Runs AFTER the crisis check (which needs the original words) and BEFORE the prompt
and the summaries reach OpenClaw. Plain regexes, standard library only.
shortcut: pattern list covers TW phone/ID, email, card numbers and API keys only; add
names/addresses with a proper NER pass when Havenby sends free text to a model.
"""
import re

PATTERNS = [
    ("api_key", re.compile(r"\b(?:nvapi|sk)-[A-Za-z0-9_\-]{10,}")),
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("tw_id", re.compile(r"\b[A-Z][12]\d{8}\b")),
    ("card", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("phone", re.compile(r"(?<!\d)09\d{2}[- ]?\d{3}[- ]?\d{3}(?!\d)")),          # TW mobile
    ("phone", re.compile(r"(?<!\d)\(?0(?!800)[2-8]\)?[- ]?\d{3,4}[- ]?\d{4}(?!\d)")),  # TW landline; 0800 hotlines kept
]


def redact(text):
    """Return (redacted_text, {kind: count})."""
    counts = {}
    for kind, rx in PATTERNS:
        text, n = rx.subn(f"[{kind} removed]", text)
        if n:
            counts[kind] = counts.get(kind, 0) + n
    return text, counts
