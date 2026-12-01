from __future__ import annotations

import json

from .models import FIELD_NAMES, ContractReport

ICON = {"verified": "verified", "ungrounded": "NOT IN TEXT", "not_found": "not stated", "missing": "no answer"}


def to_markdown(r: ContractReport) -> str:
    out = [f"# {r.source}", "", f"Grounding: {r.grounding_rate:.0%} of extracted values matched to the contract text.", ""]
    out += ["| Field | Value | Status |", "|---|---|---|"]
    for name in FIELD_NAMES:
        f = r.fields[name]
        out.append(f"| {name} | {f.value.replace('|', '/') or '-'} | {ICON[f.status]} |")
    if r.risks:
        out += ["", "## Review flags", *[f"- {x}" for x in r.risks]]
    if r.issues:
        out += ["", "## Extractor warnings", *[f"- {x}" for x in r.issues]]
    return "\n".join(out) + "\n"


def to_json(r: ContractReport) -> str:
    return json.dumps(
        {
            "source": r.source,
            "grounding_rate": round(r.grounding_rate, 3),
            "fields": {
                n: {"status": f.status, "value": f.value, "quote": f.quote, "span": f.span}
                for n, f in r.fields.items()
            },
            "risks": r.risks,
            "issues": r.issues,
        },
        indent=2,
    )
