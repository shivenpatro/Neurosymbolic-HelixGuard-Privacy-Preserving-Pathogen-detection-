# Evidence and review integration contract

> **Active bacteria-only implementation (8 November 2026):** The reusable
> analysis pipeline now emits source-bound T3SS or AMR events, full
> PDA/FSM/flat/stack-disabled results and conservative review dispositions into
> strict reports. The historical Phase 3F text below remains an administrative
> snapshot; its statement that no live frontend wiring exists is not current.
> Evidence never supplies institutional approval and is never converted into a
> clinical or automatic pathogen decision.

## Read-only current-data input

The Phase 3F adapter reads only:

- `data/governance/eligibility_ledger.csv`;
- `data/governance/acquisition_register.csv`;
- `data/reports/phase3e/DATASET_READINESS_SUMMARY.json`.

It validates the recorded 1,000/20/980 cohort state, zero eligible records, 19 pending records, one quarantined record and `NOT_TRAINED` classifier status. It fails if those invariants differ. It neither opens nor accepts biological sequence paths.

## Stable administrative summary

The CLI `governance-summary` emits:

- schema version and Phase 3E source marker;
- overall governance readiness;
- classifier status;
- proposed/acquired/outstanding/provenance/eligibility counts;
- quarantine preservation and the recorded quarantined accession;
- `model_output_status: NOT_RUN`;
- `result: NO_RESULT`;
- `biological_validation_claimed: false`.

## Future frontend mapping

| UI concept | Contract field | Required presentation |
|---|---|---|
| Current model status | `classifier_status` | Show `NOT_TRAINED`; never imply a usable classifier |
| Evidence completeness | `counts` and findings | Separate acquired, verified and eligible |
| Review status | FSM state/findings | Surface pending, review-required and quarantine states |
| Governance summary | `overall_readiness` | Show `BLOCKED` while evidence gates remain open |
| Demonstration indicator | `data_classification` | Prominently show `DEMONSTRATION DATA` |
| Unavailable result | `model_output_status`, `result` | Display no result; never render a negative prediction |

No live frontend wiring was added in Phase 3F. The existing static frontend and its network/no-inference boundary remain unchanged. A future read-only endpoint may serialize these fields, but that endpoint must not perform inference, alter governance state or suppress rule explanations.

## Errors

Malformed evidence, contradictory history, changed Phase 3E invariants and invalid transitions are errors. The consumer must preserve the error or unavailable state. It must not substitute a default score, prediction, approval or eligibility decision.

