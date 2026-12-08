"""Mechanical checks for some ASD-STE100 writing rules.

This is not a compliance check: it does not use the STE controlled dictionary.
"""

import re

from digest.models import Notes

MAX_WORDS = 25
CONTRACTION = re.compile(r"\b\w+(n't|'re|'ve|'ll|'m)\b|\b(it|that|there|what|let)'s\b", re.IGNORECASE)


def violations(notes: Notes) -> list[str]:
    """Problems in the prose fields. Names, titles, tags and references are not checked."""
    texts = [
        notes.problem,
        notes.thesis,
        *notes.architecture,
        *notes.tradeoffs,
        *notes.lessons,
        *notes.numbers,
    ]
    found = []
    for text in texts:
        for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
            words = len(sentence.split())
            if words > MAX_WORDS:
                found.append(f"{words} words: {sentence}")
            if CONTRACTION.search(sentence):
                found.append(f"contraction: {sentence}")
            if ";" in sentence:
                found.append(f"semicolon: {sentence}")
            if re.match(r"[A-Z][a-z]{2,}ing\b", sentence):
                found.append(f"starts with an -ing word: {sentence}")
    return found
