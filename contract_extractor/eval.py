"""Score an extractor against hand-labelled contracts in data/.

    python -m contract_extractor.eval --offline     # regex baseline
    python -m contract_extractor.eval               # Claude (needs credentials)

Metrics
- accuracy: share of (contract, field) pairs where found/not-found matches the
  label and, when found, every expected token appears in the value.
- grounding: share of extracted values whose quote was found in the contract.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from .extract import extract_file
from .llm import ClaudeLLM
from .models import FIELD_NAMES, CheckedField
from .offline import OfflineLLM

DATA = Path(__file__).resolve().parent.parent / "data"


def _tokens(value: str) -> list[str]:
    value = re.sub(r"(?<=\d),(?=\d)", "", value.lower())
    return re.findall(r"[a-z0-9]+", value)


def is_correct(pred: CheckedField, gold: dict) -> bool:
    found = pred.status in ("verified", "ungrounded")
    if found != gold["found"]:
        return False
    if not found:
        return True
    toks = _tokens(pred.value)
    return all(any(t == g or (len(g) >= 4 and t.startswith(g)) for t in toks) for g in gold["expect"])


def run(llm, data_dir: Path = DATA) -> dict:
    gold = json.loads((data_dir / "gold.json").read_text(encoding="utf-8"))
    per_field = {f: [0, 0] for f in FIELD_NAMES}
    misses: list[str] = []
    grounded = extracted = 0
    for name, labels in gold.items():
        if name.startswith("_"):
            continue
        report = extract_file(data_dir / "contracts" / name, llm)
        for field in FIELD_NAMES:
            pred = report.fields[field]
            ok = is_correct(pred, labels[field])
            per_field[field][0] += ok
            per_field[field][1] += 1
            if not ok:
                misses.append(f"{name} / {field}: got {pred.status} {pred.value[:60]!r}")
            if pred.status in ("verified", "ungrounded"):
                extracted += 1
                grounded += pred.status == "verified"
    correct = sum(c for c, _ in per_field.values())
    total = sum(t for _, t in per_field.values())
    return {
        "accuracy": correct / total,
        "grounding": grounded / extracted if extracted else 1.0,
        "per_field": {f: f"{c}/{t}" for f, (c, t) in per_field.items()},
        "misses": misses,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--offline", action="store_true")
    args = p.parse_args(argv)
    result = run(OfflineLLM() if args.offline else ClaudeLLM())
    print(f"backend:   {'regex baseline' if args.offline else 'claude'}")
    print(f"accuracy:  {result['accuracy']:.0%}")
    print(f"grounding: {result['grounding']:.0%}")
    for f, score in result["per_field"].items():
        print(f"  {f:<30} {score}")
    if result["misses"]:
        print("misses:")
        for m in result["misses"]:
            print(f"  - {m}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
