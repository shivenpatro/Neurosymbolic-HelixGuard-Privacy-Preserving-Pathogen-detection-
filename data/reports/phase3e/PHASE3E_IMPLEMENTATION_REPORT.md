# Phase 3E implementation report

**Project:** Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection  
**Date:** 7 November 2026, Asia/Calcutta  
**Phase outcome:** COMPLETE WITHIN THE AUTHORIZED METADATA-GOVERNANCE SCOPE  
**Outcome classification:** A — governance infrastructure implemented; dataset and Feature Contract approvals remain outstanding  
**Overall readiness:** BLOCKED  
**Classifier status:** NOT TRAINED

## 1. Implementation completed

Phase 3E implemented a deterministic, metadata-only governance layer around the unchanged proposed cohort:

- one eligibility row and one acquisition-status row for every proposed accession;
- separate provenance receipts for the 20 records with existing pilot evidence;
- a partition/leakage risk register retaining all known taxonomy intersections;
- a machine-readable Feature Contract closure register and human decision records;
- an honest sealed-test custody policy;
- a dependency-free readiness calculator with hard schema/status/manifest gates;
- focused unit tests using explicitly synthetic metadata fixtures;
- matching JSON and Markdown readiness outputs.

No frontend change was necessary. Sprint 1 is static and has no backend. Connecting it to the registers would require a new read-only data integration layer, so the existing Phase 3D integration contract remains the controlling future interface.

## 2. Files created

### Governance records and documentation

- data/governance/eligibility_ledger.csv
- data/governance/acquisition_register.csv
- data/governance/provenance_receipts.csv
- data/governance/partition_leakage_register.csv
- data/governance/feature_contract_closure_register.csv
- data/governance/GOVERNANCE_SCHEMA.md
- data/governance/SEALED_TEST_CUSTODY.md
- data/governance/FEATURE_CONTRACT_DECISION_RECORDS.md

### Software and focused tests

- tools/governance/build_governance_records.py
- tools/governance/readiness_report.py
- tools/governance/test_readiness_report.py

### Phase 3E reports

- data/reports/phase3e/DATASET_READINESS_SUMMARY.json
- data/reports/phase3e/DATASET_READINESS_SUMMARY.md
- data/reports/phase3e/PHASE3E_IMPLEMENTATION_REPORT.md

## 3. Existing files modified

None. The proposed manifest, pilot manifest, source labels, accessions, partitions, Phase 0–3D reports, model/environment artifacts, frontend and PROJECT_STATE.md were not edited.

## 4. Deterministic governance builder

tools/governance/build_governance_records.py reads only four metadata CSVs with pinned hashes:

| Input | Required SHA-256 |
|---|---|
| data/manifests/bacterial_cohort_proposed.csv | 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a |
| data/manifests/bacterial_pilot20_manifest.csv | 83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f |
| data/manifests/bacterial_pilot20_provenance_review_v3.csv | 51e5f5d81a92b4b757e0eb40b23412fcecad2c35003837ff48eb6879ff8056b3 |
| data/manifests/bacterial_pilot20_retrieval_receipt.csv | cd94945d61788c4088c6071dccd7f214faf0f1e961b01c5dd3b4261efe872a39 |

The builder validates row counts, unique accessions, pilot membership, provenance distribution, quarantine identity and successful historical pilot receipt statuses. It creates five deterministic CSV byte streams and has a check mode that compares them with disk without writing.

The historical provenance v3 CSV contains unquoted commas in the provenance_note field for 19 rows. Python correctly exposed those fragments as extra fields. The builder now rejoins every fragment only for that known field and file, preserving all text and leaving the historical source unchanged. No malformed field is discarded.

## 5. Initial eligibility ledger

| State | Count |
|---|---:|
| Proposed records | 1,000 |
| Acquired | 20 |
| Not acquired | 980 |
| Provenance VERIFIED | 0 |
| Provenance NOT_VERIFIED | 999 |
| Provenance REVIEW_REQUIRED | 1 |
| Eligibility ELIGIBLE | 0 |
| Eligibility PENDING | 19 |
| Eligibility NOT_ASSESSED | 980 |
| Eligibility QUARANTINED | 1 |
| Eligibility INELIGIBLE | 0 |

The 999 NOT_VERIFIED count includes 19 acquired pilot records and 980 unacquired proposal records. It does not imply that provenance review was attempted for the 980.

GCF_000176475.1 retains source label Pathogenic, original partition 1, proposed split train, ACQUIRED status, REVIEW_REQUIRED provenance and QUARANTINED eligibility. Its approval reference points to owner decision D1. It was not replaced or relabelled.

## 6. Partition preservation

| Split | Source partitions | Proposed | Acquired | Eligible |
|---|---|---:|---:|---:|
| Training | 1, 2, 4 | 600 | 20 | 0 |
| Validation | 3 | 200 | 0 | 0 |
| Sealed test | 5 | 200 | 0 | 0 |

The proposal remains 600 training, 200 validation and 200 sealed test. The 1,000 records are not treated as 1,000 training records.

## 7. Provenance evidence available

The provenance register contains 20 receipts linked to existing Phase 3C/3C.2 metadata:

- 19 retain NOT_VERIFIED because no independent local provenance metadata was available in the recorded review;
- one retains REVIEW_REQUIRED because existing NCBI-derived metadata records suppression, a failed taxonomy check and ANI discrepancy;
- source-terms review is NOT_REVIEWED for every row;
- no receipt grants modelling eligibility.

The remaining 980 records have no provenance-receipt row. Their eligibility-ledger provenance status remains NOT_VERIFIED and their evidence reference is blank.

## 8. Partition and leakage status

The register retains:

- training/validation taxonomy intersections 33038, 40324 and 61645;
- training/test intersections 195 and 550;
- no taxonomy-ID intersection found for validation/test in the current proposed metadata.

Every BioSample, assembly-group and homology field remains NOT_ASSESSED. All six register rows set independence_claim_permitted=FALSE and reviewer_decision=PENDING. No partition was changed and no record was automatically excluded.

## 9. Feature Contract closure status

FC-01, FC-04, FC-05, FC-06, FC-07 and FC-09 each have:

- an owner-approved principle where one exists;
- the exact unresolved question;
- scientific/reproducibility impact;
- required decision evidence;
- conceptual alternatives without selecting one;
- required reviewer roles;
- OPEN approval status;
- an explicit future-execution gate.

No qualified specialist review is recorded. All six machine-readable closure rows remain OPEN and block applicable biological execution. Software tests did not convert any recommendation into a decision.

## 10. Sealed-test custody

Current status is **PROPOSED / NOT YET CUSTODY-VERIFIED**.

The policy defines the partition identity, future Evaluation Custodian role, authorization record, permitted access conditions, access-event fields, deviation handling and final release gate. No custodian, access-control mechanism or access authorization record is evidenced. No test outcome was accessed.

## 11. Readiness calculator

tools/governance/readiness_report.py:

- rejects biological sequence/archive and model-cache input paths;
- checks required columns and allowed statuses;
- rejects duplicate accession IDs;
- requires exact manifest/ledger/acquisition membership;
- verifies labels, partitions and splits against the manifest;
- prevents ELIGIBLE without acquisition, VERIFIED provenance, approved terms, completed reviews and traceable approval;
- requires reasons and approval references for INELIGIBLE or QUARANTINED;
- validates the five known taxonomy intersections and forbids an independence claim with current evidence;
- reads the explicit custody status;
- emits only BLOCKED, GOVERNANCE_INCOMPLETE, READY_FOR_REVIEW or READY_FOR_SEPARATE_AUTHORIZATION;
- never emits READY_FOR_TRAINING and calculates no fictitious readiness score.

Current output: **BLOCKED**.

Blocking conditions emitted:

1. 980 proposed records are not acquired.
2. All 20 acquired records lack VERIFIED provenance.
3. No proposed record is established as ELIGIBLE.
4. FC-01, FC-04, FC-05, FC-06, FC-07 and FC-09 remain open.
5. BioSample, assembly-group and homology evidence remains incomplete.
6. Sealed-test custody is not verified.

## 12. Tests and commands

Executed with the existing Python 3.11.9 virtual environment; no dependency was installed.

| Command | Exit | Result |
|---|---:|---|
| .venv/Scripts/python.exe -B tools/governance/build_governance_records.py build | 0 after targeted parser fix | Five registers created |
| .venv/Scripts/python.exe -B tools/governance/build_governance_records.py check | 0 | Deterministic byte comparison passed |
| .venv/Scripts/python.exe -B tools/governance/test_readiness_report.py | 0 after test-fixture fix | 7/7 focused synthetic-metadata tests passed |
| .venv/Scripts/python.exe -B tools/governance/readiness_report.py | 0 | JSON and Markdown written; BLOCKED, 1,000/20/0 |
| .venv/Scripts/python.exe -B tools/governance/readiness_report.py --check | 0 | Saved JSON and Markdown agree with current registers |

Synthetic tests cover valid rendering/count agreement, missing columns, duplicate accessions, invalid status, manifest mismatch, illegal eligibility promotion and biological-path rejection.

The first builder invocation exited 1 before creating any register because of the historical unquoted note commas described above. The first test invocation reported 6 passing and one test-harness error because DictWriter rejected a deliberately removed header while the row still contained that key. The fixture was narrowed; no calculator logic changed. The rerun passed 7/7.

Artifact-tool CSV imports then verified these used ranges:

- eligibility ledger: A1:V1001;
- acquisition register: A1:P1001;
- provenance receipts: A1:O21;
- partition/leakage register: A1:P7;
- Feature Contract closure register: A1:J7.

The requested temporary node_modules junction was denied by Windows permissions. A read-only fallback using the same bundled artifact-tool package through NODE_PATH succeeded. No project file was changed by the failed junction attempt.

## 13. Acceptance assessment

| Criterion | Result |
|---|---|
| Ledger represents all 1,000 manifest accessions | PASS |
| Pilot retains 19 NOT_VERIFIED and one REVIEW_REQUIRED | PASS |
| GCF_000176475.1 remains quarantined | PASS |
| Unknown records remain unapproved | PASS |
| Acquisition and eligibility are separate | PASS |
| Split counts remain 600/200/200 | PASS |
| Known taxonomy overlaps retained | PASS |
| Homology independence not claimed | PASS |
| Sealed-test custody status is honest | PASS |
| Six open FC items have structured decision records | PASS |
| Calculator runs on synthetic metadata fixtures | PASS, 7/7 |
| JSON and Markdown outputs agree | PASS |
| No biological/model/GPU/training/evaluation access | PASS |
| Existing manifests and historical reports preserved | PASS |
| Git HEAD, branch, remote and index unchanged | PASS; verified at final handoff |

Phase 3E is complete as a governance implementation phase. Outcome B is not achieved because the external evidence, specialist reviews and owner approvals remain open.

## 14. Required Phase 3E.1 follow-up

A narrow Phase 3E.1 should obtain and record, without biological processing beyond separately authorized scope:

1. source-specific terms/usage review for planned acquisition and publication;
2. authorized acquisition evidence for the exact outstanding manifest records;
3. record-level provenance and taxonomy disposition;
4. BioSample/assembly-group and appropriately governed homology evidence for the intended independence claims;
5. qualified specialist reviews and exact specifications for FC-01/04/05/06/07/09;
6. owner approvals recorded after those reviews;
7. an assigned Evaluation Custodian and evidenced custody/access mechanism.

Only after these gates genuinely close may the project request separate authorization for biological feature generation and classifier fitting.

## 15. Future classifier checkpoint

The following message is reserved for a later checkpoint and is **not true in Phase 3E**:

**WE HAVE REACHED THE CLASSIFIER TRAINING GATE. THE TEAM MUST NOW TAKE RESPONSIBILITY FOR THE BIOLOGICAL CLASSIFIER TRAINING.**

Do not issue that statement as the current project status until the evidence-backed governance, dataset, Feature Contract and authorization gates are closed.

## 16. Non-execution declaration

Phase 3E did not open, parse, scan, decompress, hash or transform genome archives or FASTA content. It did not load DNABERT-S or its tokenizer, use the GPU, generate biological embeddings or predictions, fit/evaluate a classifier, access sealed-test outcomes, acquire data, install dependencies, implement CKKS, or change Git configuration/history/index.
