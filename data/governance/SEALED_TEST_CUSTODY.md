# Sealed-test custody record

**Project:** Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection  
**Custody record version:** helixguard-sealed-test-custody-v1  
**Current custody status:** PROPOSED / NOT YET CUSTODY-VERIFIED

## Partition identity

The sealed test is the 200 records assigned to proposed_split=test in data/manifests/bacterial_cohort_proposed.csv. Every row originates from source partition 5. The proposal contains 154 source-positive and 46 source-negative records. This document does not acquire, inspect or expose their biological sequence data or outcomes.

## Custodian role

The responsible role must be designated as **Evaluation Custodian** before test acquisition or access. No person is assigned by the current evidence. The custodian must be independent of iterative model-selection decisions to the extent practical for the capstone team.

## Access authorization record

Current authorization record: **NOT AVAILABLE**.

An acceptable record must identify:

- the project owner granting access;
- the evaluation custodian;
- the exact test manifest hash and eligibility-ledger version;
- the frozen model, feature, threshold and evaluation-protocol identifiers;
- permitted purpose and access window;
- permitted number of final evaluations;
- deviation and incident procedure.

## Permitted access conditions

Test access is permitted only after:

1. test records have documented acquisition/provenance and terminal eligibility decisions;
2. the Feature Contract is closed and the feature implementation is frozen;
3. the downstream classifier and k-mer baseline artifacts are frozen after training/validation work;
4. decision threshold, calibration and metric definitions are frozen;
5. an approved evaluation protocol and access authorization record exist;
6. a custodian can record every access event.

Metadata may be reviewed for predeclared grouping and leakage governance without using test performance outcomes. This exception does not authorize sequence access or iterative test evaluation.

## Prohibited uses

The sealed test must not be used for feature-policy choices, eligibility-rule tuning, hyperparameter selection, regularization selection, thresholding, calibration, model selection, error-driven redesign or repeated performance optimization.

The 200 test records must never be counted as training records. The project remains 600 training, 200 validation and 200 sealed test.

## Required access-event record

Each future event must record:

- event identifier;
- UTC timestamp;
- authorized actor and custodian;
- authorization reference;
- exact data/ledger/model/protocol versions;
- action and stated purpose;
- output artifact identifiers;
- success/failure;
- deviations or incidents.

No access events exist in Phase 3E.

## Deviation reporting

Any premature access, repeated evaluation, version mismatch, missing receipt or use of test outcomes for iterative development must be recorded immediately. The resulting evaluation cannot be described as an untouched first sealed-test result. Corrective action requires owner and qualified reviewer assessment.

## Final evaluation release gate

Release requires an immutable evaluation record, verified access log, frozen input/artifact identities, complete limitation reporting and explicit owner approval. A report file or completed CSV alone does not satisfy this gate.

## Current conclusion

The custody policy is documented, but no access-control mechanism, custodian assignment or authorization record is evidenced. The sealed test is therefore **not custody-verified**, not acquired, and not evaluated.
