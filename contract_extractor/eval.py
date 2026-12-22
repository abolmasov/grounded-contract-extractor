"""Score an extractor against hand-labelled contracts in data/.

    python -m contract_extractor.eval --offline     # regex baseline
    python -m contract_extractor.eval               # Claude (needs credentials)

Accuracy requires a label-matching value and a source quote, or an explicit
not-found answer for a labelled absence. Grounding checks quote presence only.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from .extract import extract_file
from .llm import ClaudeLLM
from .models import FIELD_NAMES, CheckedField
from .offline import OfflineLLM

DATA = Path(__file__).resolve().parent.parent / "data"


def _tokens(value: str) -> list[str]:
    value = re.sub(r"(?<=\d),(?=\d)", "", value.lower())
    return re.findall(r"[a-z0-9]+", value)


OUTCOMES = {
    "correct_extraction": "Correct extractions",
    "correct_absence": "Correct not-stated answers",
    "missed_clause": "Missed clauses",
    "unsupported_answer": "Unsupported answers",
    "incorrect_value": "Incorrect values with a source quote",
    "missing_response": "Missing responses for absent clauses",
}


def classify(pred: CheckedField, gold: dict) -> str:
    if pred.status in ("not_found", "missing"):
        if gold["found"]:
            return "missed_clause"
        return "correct_absence" if pred.status == "not_found" else "missing_response"
    if pred.status == "ungrounded" or not gold["found"]:
        return "unsupported_answer"
    toks = _tokens(pred.value)
    if all(any(t == g or (len(g) >= 4 and t.startswith(g)) for t in toks) for g in gold["expect"]):
        return "correct_extraction"
    return "incorrect_value"


def is_correct(pred: CheckedField, gold: dict) -> bool:
    return classify(pred, gold) in ("correct_extraction", "correct_absence")


def run(llm, data_dir: Path = DATA) -> dict:
    gold = json.loads((data_dir / "gold.json").read_text(encoding="utf-8"))
    per_field = {f: [0, 0] for f in FIELD_NAMES}
    outcomes: Counter = Counter()
    errors: list[dict] = []
    grounded = extracted = contracts = 0
    for name, labels in sorted(gold.items()):
        if name.startswith("_"):
            continue
        contracts += 1
        report = extract_file(data_dir / "contracts" / name, llm)
        for field in FIELD_NAMES:
            pred = report.fields[field]
            outcome = classify(pred, labels[field])
            outcomes[outcome] += 1
            ok = outcome in ("correct_extraction", "correct_absence")
            per_field[field][0] += ok
            per_field[field][1] += 1
            if not ok:
                errors.append({
                    "contract": name,
                    "field": field,
                    "outcome": outcome,
                    "status": pred.status,
                    "value": pred.value[:60],
                    "expected_tokens": labels[field]["expect"],
                })
            if pred.status in ("verified", "ungrounded"):
                extracted += 1
                grounded += pred.status == "verified"
    correct = sum(c for c, _ in per_field.values())
    total = sum(t for _, t in per_field.values())
    if not total:
        raise ValueError("Evaluation dataset contains no labelled contracts")
    return {
        "contracts": contracts,
        "field_pairs": total,
        "accuracy": correct / total,
        "grounding": grounded / extracted if extracted else None,
        "grounded": grounded,
        "extracted": extracted,
        "outcomes": {key: outcomes[key] for key in OUTCOMES},
        "per_field": {f: f"{c}/{t}" for f, (c, t) in per_field.items()},
        "errors": errors,
    }


def markdown_report(backend: str, result: dict) -> str:
    grounding = (
        f"{result['grounding']:.1%} ({result['grounded']}/{result['extracted']})"
        if result["grounding"] is not None else "N/A (no extracted values)"
    )
    lines = [
        "# Contract extraction evaluation",
        "",
        f"- Backend: {backend}",
        f"- Dataset: {result['contracts']} fictional contracts, {result['field_pairs']} labelled fields",
        f"- Field accuracy: {result['accuracy']:.1%}",
        f"- Quote grounding: {grounding}",
        "",
        "## Outcomes",
        "",
        "| Outcome | Count |",
        "| --- | ---: |",
    ]
    lines.extend(f"| {label} | {result['outcomes'][key]} |" for key, label in OUTCOMES.items())
    lines.extend(["", "## Per-field accuracy", "", "| Field | Correct / total |", "| --- | ---: |"])
    lines.extend(f"| `{name}` | {score} |" for name, score in result["per_field"].items())
    lines.extend(["", "## Errors", ""])
    for error in result["errors"]:
        value = json.dumps(error["value"], ensure_ascii=False).replace("`", "\\u0060").replace("<", "\\u003c")
        expected = ", ".join(error["expected_tokens"]) or "not stated"
        lines.append(
            f"- **{error['contract']} / {error['field']}**: "
            f"{OUTCOMES[error['outcome']]} (status: {error['status']}, value: `{value}`; expected: {expected})."
        )
    if not result["errors"]:
        lines.append("No errors on this fixture set.")
    lines.extend([
        "",
        "A quote match verifies that the quoted words occur in the source, not that they support the conclusion.",
        "The token-based scorer is lenient, and this small fictional set is a regression check, not a model benchmark.",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--offline", action="store_true")
    p.add_argument("--format", choices=["markdown", "json"], default="markdown")
    args = p.parse_args(argv)
    backend = "Regex baseline (offline)" if args.offline else "Claude (live)"
    result = run(OfflineLLM() if args.offline else ClaudeLLM())
    if args.format == "json":
        print(json.dumps({"backend": backend, **result}, indent=2))
    else:
        print(markdown_report(backend, result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
