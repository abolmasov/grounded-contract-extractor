from __future__ import annotations

from pathlib import Path

from .grounding import check
from .llm import LLMError, StructuredLLM
from .models import FIELD_GUIDE, FIELD_NAMES, CheckedField, ContractReport, Extraction
from .risks import review

SYSTEM = """You extract key commercial terms from contracts for a legal reviewer.
Return exactly one entry for each requested field.
- found: false when the contract does not state the term. Do not infer terms from industry norms.
- value: a short normalized answer following the field guide.
- quote: copy the supporting sentence from the contract character for character.
  Do not paraphrase, merge sentences from different places, or add ellipses.
  The quote is checked by software against the original text; a quote that does not match is rejected."""


def build_prompt(text: str) -> str:
    guide = "\n".join(f"- {name}: {FIELD_GUIDE[name]}" for name in FIELD_NAMES)
    return f"Fields:\n{guide}\n\n<contract>\n{text}\n</contract>"


def extract(text: str, llm: StructuredLLM, source: str = "<text>") -> ContractReport:
    issues: list[str] = []
    try:
        result = llm.generate(system=SYSTEM, prompt=build_prompt(text), schema=Extraction)
    except LLMError as exc:
        issues.append(f"extraction failed: {exc}")
        result = Extraction(fields=[])

    fields: dict[str, CheckedField] = {}
    for item in result.fields:
        if item.field in fields:
            issues.append(f"duplicate entry for '{item.field}' ignored")
            continue
        fields[item.field] = check(text, item)
    for name in FIELD_NAMES:
        if name not in fields:
            fields[name] = CheckedField(name, "missing")
            issues.append(f"model returned no entry for '{name}'")

    return ContractReport(source, fields, review(fields), issues)


def extract_file(path: Path, llm: StructuredLLM) -> ContractReport:
    return extract(path.read_text(encoding="utf-8"), llm, source=path.name)
