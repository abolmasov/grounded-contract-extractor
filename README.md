# grounded-contract-extractor

Pulls key commercial terms out of contracts (renewal, notice periods, liability cap, payment terms, governing law, and others) and **checks every answer against the source text**. A value the software can't locate verbatim in the contract is flagged, not trusted.

> Proof-of-concept. It targets the boring job of reading 30-page agreements to find the three clauses that matter, and avoids the usual failure of LLM extractors: confident answers that aren't in the document.

## How it works

```
contract.txt
    │
    ▼
┌───────────────────────────┐
│ Claude, JSON schema output│  one entry per field:
│ "copy the sentence        │  found, value, quote
│  character for character" │
└────────────┬──────────────┘
             ▼
┌───────────────────────────┐
│ grounding check           │  normalizes whitespace, smart quotes and dashes,
│ (deterministic)           │  then finds the quote in the source and records
└────────────┬──────────────┘  character offsets → verified | ungrounded
             ▼
┌───────────────────────────┐
│ review rules              │  run on verified values only:
│ (deterministic)           │  long renewal notice, no liability cap,
└────────────┬──────────────┘  no termination for convenience, slow payment
             ▼
   Markdown / JSON report with status per field
```

Design choices:

- **Evidence or it didn't happen.** Each value carries a quote and a character span in the original file. A quote that doesn't match the text becomes `ungrounded` and goes on the review list.
- **"Not stated" is a real answer.** The schema has an explicit `found` flag, and the prompt forbids filling gaps from industry norms. A missing liability cap is a finding, not a blank.
- **The rules are code, not prompts.** Risk flags come from plain Python over verified values, so they are testable and repeatable.
- **Measured, not guessed.** `contract_extractor.eval` scores any backend against hand-labelled contracts. The regex baseline in `offline.py` sets the score to beat.
- **Refusal fallback is on.** Requests use the server-side `fallbacks: "default"` option.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# No API key needed: regex baseline
python -m contract_extractor --offline data/contracts/saas_subscription.txt
python -m contract_extractor.eval --offline

# With Claude (ANTHROPIC_API_KEY, or an `ant auth login` profile)
python -m contract_extractor data/contracts/*.txt
python -m contract_extractor --json my_contract.txt > terms.json
python -m contract_extractor.eval
```

## Evaluation

`data/` holds three fictional contracts (a SaaS subscription, a consulting MSA, and a vendor data-processing agreement) with hand-labelled answers in `data/gold.json`. They were written to include traps: a heading that contains "renewal", a contract that explicitly does **not** auto-renew, a term that starts "on the date of the last signature", and a vendor with **no** liability cap.

The checked-in [offline evaluation report](data/offline-eval.md) is generated directly from those fixtures:

```bash
python -m contract_extractor.eval --offline > data/offline-eval.md
python -m contract_extractor.eval --offline --format json
```

The regex baseline scored **26/30 fields (86.7%)**: 24 correct extractions, 2 correct not-stated answers, 3 missed clauses, no unsupported answers, and 1 incorrect value with a matching source quote. All 25 returned quotes matched the source, illustrating why quote grounding and correctness are reported separately. A matching quote does not prove the value interprets it correctly.

A correct extraction needs both a source quote and a value that matches the expected tokens. The report separately counts values returned without a matching quote or for a labelled absence as unsupported, and expected clauses answered as not found (or omitted) as missed. An omitted field is never scored as a correct absence.

Run `python -m contract_extractor.eval` with credentials to score Claude on the same fixtures. The checked-in report is offline only; it does not measure Claude. Token scoring is lenient and three fictional contracts are too few to compare models or estimate performance on real contracts.

## Layout

| Path | Role |
|---|---|
| `contract_extractor/extract.py` | Prompt, LLM call, assembly of per-field results |
| `contract_extractor/grounding.py` | Quote-to-source matching with offset mapping |
| `contract_extractor/risks.py` | Deterministic review rules |
| `contract_extractor/offline.py` | Regex baseline / offline backend |
| `contract_extractor/eval.py` | Reproducible outcome and grounding reports against `data/gold.json` |
| `contract_extractor/llm.py` | Claude backend with JSON-schema output |

## Tests

```bash
pytest -q
```

Tests cover span matching (whitespace, smart quotes, paraphrase rejection), flagging of made-up quotes, the rule that risk checks ignore ungrounded values, the eval scorer, and schema strictness. No network calls.

## Next steps

- PDF input with page-level citations (Claude `document` blocks + `page_location`)
- Clause comparison against a company playbook ("our standard cap is 12 months of fees")
- Bigger labelled set and a per-field confusion report

## Disclaimer

Sample contracts are fictional. Output is a review aid, not legal advice.

## License

MIT
