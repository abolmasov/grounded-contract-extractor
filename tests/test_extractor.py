from __future__ import annotations

import json

from contract_extractor.eval import classify, is_correct, main, run
from contract_extractor.extract import extract
from contract_extractor.grounding import find_span
from contract_extractor.llm import strict_json_schema
from contract_extractor.models import FIELD_NAMES, CheckedField, ExtractedField, Extraction
from contract_extractor.offline import OfflineLLM
from contract_extractor.risks import review

CONTRACT = """1. Term.  The initial term is twelve (12)
months.
2. Renewal. This Agreement renews automatically unless notice is given ninety (90) days before expiry.
3. Law. Governed by the laws of Ireland."""


def test_span_survives_whitespace_and_smart_quotes() -> None:
    src = 'The “Customer”   shall pay\nwithin 30 days.'
    span = find_span(src, '"Customer" shall pay within 30 days.')
    assert span is not None
    assert src[span[0] : span[1]].startswith("“Customer")


def test_span_rejects_paraphrase() -> None:
    assert find_span(CONTRACT, "The customer must pay within 30 days.") is None


class ScriptedLLM:
    def __init__(self, fields):
        self.fields = fields

    def generate(self, *, system, prompt, schema):
        return Extraction(fields=self.fields)


def _f(name, value, quote, found=True):
    return ExtractedField(field=name, found=found, value=value, quote=quote)


def test_hallucinated_quote_is_flagged_not_trusted() -> None:
    llm = ScriptedLLM([
        _f("initial_term", "12 months", "The initial term is twelve (12) months."),
        _f("governing_law", "Delaware", "Governed by the laws of Delaware."),  # not in text
        _f("auto_renewal", "Yes", "This Agreement renews automatically unless notice is given ninety (90) days before expiry."),
        _f("renewal_notice", "90 days", "notice is given ninety (90) days before expiry"),
    ])
    report = extract(CONTRACT, llm)
    assert report.fields["initial_term"].status == "verified"
    assert report.fields["governing_law"].status == "ungrounded"
    assert any("governing_law" in r for r in report.risks)
    assert any("90 days" in r for r in report.risks)
    # every field not returned is reported, never silently dropped
    assert report.fields["liability_cap"].status == "missing"
    assert sum("no entry" in i for i in report.issues) == len(FIELD_NAMES) - 4


def test_risk_rules_ignore_ungrounded_values() -> None:
    fields = {"payment_terms": CheckedField("payment_terms", "ungrounded", "120 days")}
    risks = review(fields)
    assert not any(r.startswith("Long payment terms") for r in risks)
    assert any("could not be matched" in r for r in risks)


def test_absent_liability_cap_is_a_risk() -> None:
    fields = {"liability_cap": CheckedField("liability_cap", "not_found")}
    assert review(fields) == ["No liability cap found."]


def test_eval_matching_rules() -> None:
    assert is_correct(CheckedField("x", "verified", "USD 200,000"), {"found": True, "expect": ["200000"]})
    assert is_correct(CheckedField("x", "not_found"), {"found": False, "expect": []})
    assert not is_correct(CheckedField("x", "verified", "Yes, 45 days notice"), {"found": True, "expect": ["no"]})
    assert is_correct(CheckedField("x", "verified", "Indefinitely"), {"found": True, "expect": ["indefinite"]})


def test_offline_baseline_eval_runs() -> None:
    result = run(OfflineLLM())
    assert result["field_pairs"] == 30
    assert result["accuracy"] == 26 / 30
    assert result["grounding"] == 1.0  # right quote location does not imply right interpretation
    assert result["outcomes"] == {
        "correct_extraction": 24,
        "correct_absence": 2,
        "missed_clause": 3,
        "unsupported_answer": 0,
        "incorrect_value": 1,
        "missing_response": 0,
    }


def test_eval_does_not_reward_unsupported_values_or_omissions() -> None:
    present = {"found": True, "expect": ["ireland"]}
    absent = {"found": False, "expect": []}
    ungrounded = CheckedField("governing_law", "ungrounded", "Ireland")
    verified = CheckedField("governing_law", "verified", "Ireland")
    missing = CheckedField("governing_law", "missing")
    assert not is_correct(ungrounded, present)
    assert classify(ungrounded, present) == "unsupported_answer"
    assert classify(verified, absent) == "unsupported_answer"
    assert classify(missing, present) == "missed_clause"
    assert classify(missing, absent) == "missing_response"


def test_eval_json_reports_outcome_categories(capsys) -> None:
    assert main(["--offline", "--format", "json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["contracts"] == 3
    assert sum(report["outcomes"].values()) == report["field_pairs"]
    assert len(report["errors"]) == 4


def test_schema_is_strict() -> None:
    text = json.dumps(strict_json_schema(Extraction))
    assert "$ref" not in text
    assert '"additionalProperties": false' in text
