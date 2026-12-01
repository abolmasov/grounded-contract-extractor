"""Check every quoted value against the source text.

A value counts as `verified` only if its supporting quote appears in the
contract (after normalizing whitespace, quote marks and dashes). Anything else
is shown to the reviewer as `ungrounded` instead of being silently trusted.
"""
from __future__ import annotations

import re

from .models import CheckedField, ExtractedField

_TRANSLATE = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"})


def _normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Collapse whitespace and unify punctuation, keeping a map back to original offsets."""
    out: list[str] = []
    index: list[int] = []
    prev_space = True
    for i, ch in enumerate(text.translate(_TRANSLATE)):
        if ch.isspace():
            if prev_space:
                continue
            ch, prev_space = " ", True
        else:
            prev_space = False
        out.append(ch.lower())
        index.append(i)
    return "".join(out).rstrip(), index


def find_span(source: str, quote: str) -> tuple[int, int] | None:
    norm_src, index = _normalize_with_map(source)
    quote = quote.strip()
    if len(quote) > 1 and quote[0] == quote[-1] == '"':  # model wrapped the whole quote in quotes
        quote = quote[1:-1].strip()
    norm_quote, _ = _normalize_with_map(quote)
    if not norm_quote:
        return None
    pos = norm_src.find(norm_quote)
    if pos < 0:
        # Allow the model to drop a trailing period or leading clause number.
        trimmed = re.sub(r"^[\d.]+\s*", "", norm_quote).rstrip(".")
        if len(trimmed) < 12:
            return None
        pos = norm_src.find(trimmed)
        if pos < 0:
            return None
        norm_quote = trimmed
    return index[pos], index[pos + len(norm_quote) - 1] + 1


def check(source: str, item: ExtractedField) -> CheckedField:
    if not item.found:
        return CheckedField(item.field, "not_found")
    span = find_span(source, item.quote)
    status = "verified" if span else "ungrounded"
    return CheckedField(item.field, status, item.value.strip(), item.quote.strip(), span)
