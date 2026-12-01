from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict

FieldName = Literal[
    "parties",
    "effective_date",
    "initial_term",
    "auto_renewal",
    "renewal_notice",
    "payment_terms",
    "termination_for_convenience",
    "liability_cap",
    "confidentiality_period",
    "governing_law",
]
FIELD_NAMES: tuple[str, ...] = FieldName.__args__  # type: ignore[attr-defined]

FIELD_GUIDE = {
    "parties": "Legal names of the contracting parties, separated by ' / '.",
    "effective_date": "When the agreement starts, as written (a date, or the triggering event).",
    "initial_term": "Length of the initial term, e.g. '24 months'.",
    "auto_renewal": "Start with 'Yes' or 'No', then the renewal period if any.",
    "renewal_notice": "Notice needed to stop renewal, e.g. '90 days'. Not found if the contract does not auto-renew.",
    "payment_terms": "When invoices are due, e.g. '60 days from invoice date'.",
    "termination_for_convenience": "Start with 'Yes' or 'No'. If yes, who may terminate and the notice period.",
    "liability_cap": "The cap on liability (amount or formula). Not found if no cap is stated.",
    "confidentiality_period": "How long confidentiality obligations last.",
    "governing_law": "The jurisdiction whose law governs the contract.",
}


class ExtractedField(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: FieldName
    found: bool
    value: str  # normalized, human-readable; empty when not found
    quote: str  # exact sentence(s) copied from the contract; empty when not found


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fields: list[ExtractedField]


Status = Literal["verified", "ungrounded", "not_found", "missing"]


@dataclass
class CheckedField:
    field: str
    status: Status
    value: str = ""
    quote: str = ""
    span: tuple[int, int] | None = None  # character offsets in the original text


@dataclass
class ContractReport:
    source: str
    fields: dict[str, CheckedField]
    risks: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)

    @property
    def grounding_rate(self) -> float:
        found = [f for f in self.fields.values() if f.status in ("verified", "ungrounded")]
        return sum(f.status == "verified" for f in found) / len(found) if found else 1.0
