# Contract extraction evaluation

- Backend: Regex baseline (offline)
- Dataset: 3 fictional contracts, 30 labelled fields
- Field accuracy: 86.7%
- Quote grounding: 100.0% (25/25)

## Outcomes

| Outcome | Count |
| --- | ---: |
| Correct extractions | 24 |
| Correct not-stated answers | 2 |
| Missed clauses | 3 |
| Unsupported answers | 0 |
| Incorrect values with a source quote | 1 |
| Missing responses for absent clauses | 0 |

## Per-field accuracy

| Field | Correct / total |
| --- | ---: |
| `parties` | 3/3 |
| `effective_date` | 3/3 |
| `initial_term` | 2/3 |
| `auto_renewal` | 3/3 |
| `renewal_notice` | 2/3 |
| `payment_terms` | 3/3 |
| `termination_for_convenience` | 1/3 |
| `liability_cap` | 3/3 |
| `confidentiality_period` | 3/3 |
| `governing_law` | 3/3 |

## Errors

- **consulting_msa.txt / initial_term**: Missed clauses (status: not_found, value: `""`; expected: 1, year).
- **consulting_msa.txt / termination_for_convenience**: Incorrect values with a source quote (status: verified, value: `"Yes"`; expected: yes, 45).
- **data_processing_vendor.txt / termination_for_convenience**: Missed clauses (status: not_found, value: `""`; expected: no).
- **saas_subscription.txt / renewal_notice**: Missed clauses (status: not_found, value: `""`; expected: 90, days).

A quote match verifies that the quoted words occur in the source, not that they support the conclusion.
The token-based scorer is lenient, and this small fictional set is a regression check, not a model benchmark.
