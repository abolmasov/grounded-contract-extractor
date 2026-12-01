"""Deterministic review rules. They run only on verified values, so a risk
flag always points at text that really is in the contract."""
from __future__ import annotations

import re

from .models import CheckedField


def _days(value: str) -> int | None:
    m = re.search(r"(\d+)\s*(day|month|year)", value.lower())
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2)
    return n * {"day": 1, "month": 30, "year": 365}[unit]


def review(fields: dict[str, CheckedField]) -> list[str]:
    def verified(name: str) -> CheckedField | None:
        f = fields.get(name)
        return f if f and f.status == "verified" else None

    def absent(name: str) -> bool:
        f = fields.get(name)
        return bool(f and f.status == "not_found")

    risks: list[str] = []
    renewal, notice = verified("auto_renewal"), verified("renewal_notice")
    if renewal and renewal.value.lower().startswith("yes"):
        days = _days(notice.value) if notice else None
        if days is not None and days >= 60:
            risks.append(f"Auto-renews and needs {notice.value} notice to cancel; add a calendar reminder.")
        elif notice is None:
            risks.append("Auto-renews, but no non-renewal notice period was verified.")
    if absent("liability_cap"):
        risks.append("No liability cap found.")
    tfc = verified("termination_for_convenience")
    if tfc and tfc.value.lower().startswith("no"):
        risks.append("No termination for convenience; exit only for breach.")
    pay = verified("payment_terms")
    if pay and (_days(pay.value) or 0) > 45:
        risks.append(f"Long payment terms ({pay.value}).")
    for f in fields.values():
        if f.status == "ungrounded":
            risks.append(f"'{f.field}' could not be matched to the contract text; check it by hand.")
    return risks
