"""Regex baseline, used by `--offline` and CI.

It is deliberately simple. Its eval score is the bar the LLM extractor has
to beat, and it shows why keyword rules break on real contract wording.
"""
from __future__ import annotations

import re

from .models import FIELD_NAMES, ExtractedField, Extraction

WORDS = {"one": 1, "two": 2, "three": 3, "five": 5, "twelve": 12, "thirty": 30, "sixty": 60, "ninety": 90}


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.;])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def _first(sentences: list[str], *patterns: str) -> str | None:
    for s in sentences:
        if all(re.search(p, s, re.I) for p in patterns):
            return s
    return None


def _duration(sentence: str) -> str:
    m = re.search(r"\((\d+)\)\s*(day|month|year)s?", sentence, re.I)
    return f"{m.group(1)} {m.group(2).lower()}s" if m else sentence


def _baseline(text: str) -> dict[str, tuple[str, str] | None]:
    s = _sentences(text)
    found: dict[str, tuple[str, str] | None] = {}

    q = _first(s, r"between|parties")
    names = re.findall(r"([A-Z][\w&.,' ]+?(?:Ltd|Inc|LLC|GmbH|S\.A)\.?)", q or "")
    found["parties"] = (" / ".join(n.strip(" ,") for n in names), q) if q and names else None

    q = _first(s, r"effective|entered into|made on")
    found["effective_date"] = (q, q) if q else None

    q = _first(s, r"initial (term|period)")
    found["initial_term"] = (_duration(q), q) if q else None

    q = _first(s, r"renew")
    if q:
        no = re.search(r"not renew|does not", q, re.I)
        found["auto_renewal"] = ("No" if no else "Yes", q)
        n = re.search(r"(\d+)\)\s*days", q)
        found["renewal_notice"] = (f"{n.group(1)} days", q) if n and not no else None
    else:
        found["auto_renewal"] = found["renewal_notice"] = None

    q = _first(s, r"payable|pay|payment", r"days")
    found["payment_terms"] = (_duration(q), q) if q else None

    q = _first(s, r"terminat", r"convenience|any reason")
    found["termination_for_convenience"] = (("No" if re.search(r"may not", q, re.I) else "Yes"), q) if q else None

    q = _first(s, r"liabilit", r"exceed")
    found["liability_cap"] = (q, q) if q else None

    q = _first(s, r"confidential", r"year|indefinite")
    found["confidentiality_period"] = (_duration(q), q) if q else None

    q = _first(s, r"governed|laws of")
    m = re.search(r"laws of (?:the )?([A-Z][\w ]+?)(?:[,.]|$)", q or "")
    found["governing_law"] = (m.group(1), q) if m else None
    return found


class OfflineLLM:
    def generate(self, *, system: str, prompt: str, schema):
        if schema is not Extraction:
            raise TypeError(schema)
        text = prompt.split("<contract>\n", 1)[1].rsplit("\n</contract>", 1)[0]
        values = _baseline(text)
        return Extraction(
            fields=[
                ExtractedField(field=name, found=True, value=v[0], quote=v[1])
                if (v := values.get(name))
                else ExtractedField(field=name, found=False, value="", quote="")
                for name in FIELD_NAMES
            ]
        )
