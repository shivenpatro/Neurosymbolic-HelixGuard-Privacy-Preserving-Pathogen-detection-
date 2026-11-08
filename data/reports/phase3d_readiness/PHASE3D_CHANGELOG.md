# Phase 3D changelog

**Date:** 7 November 2026, Asia/Calcutta  
**Scope:** Documentation, metadata governance, experiment templates and conceptual integration only  
**Outcome:** Phase 3D documentation acceptance criteria satisfied; classifier training remains blocked and unauthorized.

## Files created

All new artifacts are under data/reports/phase3d_readiness/:

1. PHASE3D_READINESS_REPORT.md
2. FEATURE_CONTRACT_REGISTER.csv
3. DATASET_READINESS_MATRIX.csv
4. MODEL_EXPERIMENT_SPECIFICATION.md
5. TRAINING_READINESS_MATRIX.csv
6. EVALUATION_PROTOCOL_TEMPLATE.md
7. EXPERIMENT_RECORD_TEMPLATE.json
8. MODEL_CARD_DRAFT.md
9. MODEL_INTEGRATION_CONTRACT.md
10. PHASE3D_CHANGELOG.md

## Existing files modified

**None.** This task created the Phase 3D directory and the ten files above. It did not edit PROJECT_STATE.md, manifests, source metadata, model/environment artifacts, frontend files, genome files, scripts, Git configuration, staging or history.

## Evidence read

The assessment used local project documentation and metadata-only governance files, including:

- Complete PROJECT_STATE.md chronology through the 7 November owner checkpoint.
- PHASE0_BACTERIA_DATA_AUDIT.md and PHASE0_MODEL_AND_CKKS_FEASIBILITY.md.
- PHASE1_REPOSITORY_DATA_CONTRACT.md, docs/data/BACTERIAL_DATA_CONTRACT.md, docs/data/BACTERIAL_COHORT_SELECTION_REPORT.md and docs/data/DATA_SOURCE_PROVENANCE.md.
- environment/PHASE2B_MODEL_SMOKE_REPORT.md.
- Phase 3C, Phase 3C.1 and Phase 3C.2 closure/readiness reports.
- data/reports/PHASE3C2_OWNER_DECISION_RECORD_2026-11-07.md.
- data/reports/PHASE3D_NEXT_STAGE_READINESS_REVIEW_2026-11-07.md.
- data/reports/PHASE3C_ACCESS_AUTHORIZATION_BLOCKER.md.
- data/manifests/bacterial_cohort_proposed.csv, bacterial_pilot20_manifest.csv, bacterial_pilot20_provenance_review_v3.csv, bacterial_metadata_group_review.csv and bacterial_main_later_overlaps.csv.
- frontend/README.md.

No genome archive or FASTA content was opened or processed.

## Metadata-only verification performed

Read-only PowerShell checks recomputed:

- Proposed cohort manifest SHA-256: 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a.
- Pilot manifest SHA-256: 83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f.
- Proposed rows: 1,000; training 600, validation 200, test 200.
- Training classes: 462 positive / 138 negative.
- Validation classes: 154 positive / 46 negative.
- Test classes: 154 positive / 46 negative.
- Pilot rows: 20 unique accessions, all contained in the proposed training subset; 15 positive / 5 negative.
- Pilot provenance v3: 19 NOT_VERIFIED / 1 REVIEW_REQUIRED.
- Taxonomy intersections: training/validation 33038, 40324, 61645; training/test 195, 550; validation/test none at taxonomy-ID level.

These checks inspected CSV metadata only and do not establish biological identity, eligibility, homology independence or model performance.

## Deliverable validation

The following local non-biological checks were performed:

1. Imported each new CSV using PowerShell Import-Csv and checked header/row mapping.
   - FEATURE_CONTRACT_REGISTER.csv: 14 rows, 10 columns, zero unmapped cells; exactly FC-01 through FC-12 plus two policy rows.
   - DATASET_READINESS_MATRIX.csv: 15 rows, 16 columns, zero unmapped cells.
   - TRAINING_READINESS_MATRIX.csv: 24 rows, 8 required columns, zero unmapped cells.
2. Checked every Feature Contract status against the required vocabulary. Result: zero invalid statuses.
3. Parsed EXPERIMENT_RECORD_TEMPLATE.json using ConvertFrom-Json with deep parsing. Result: valid JSON; template UNPOPULATED, experiment NOT_RUN, classifier NOT_TRAINED, results NOT_AVAILABLE, independent test NOT_STARTED.
4. Checked required file presence and exact FC identifier coverage. Result: all required artifacts present; no missing FC ID.
5. Searched new artifacts for numeric accuracy/AUROC assignments or claims of a trained/validated classifier. Result: no fabricated metric value found. One textual safeguard says model_status cannot be READY or VALIDATED when required identity is absent; it is a prohibition, not a status claim.
6. Inspected Git status only for the new directory. Result: the directory is untracked; nothing was staged, committed or pushed.

## Validation-tool limitation

The spreadsheet artifact viewer could not import the CSV files in this local runtime. The first read-only import attempt failed because importing the artifact-tool package requested node:process, which the viewer REPL forbids. A second attempt through the persistent workbook API failed with “Workbook.record does not support nested recordings.” No project file was changed by either attempt. CSV validation therefore used the local PowerShell CSV parser plus explicit schema, null-mapping, identifier and status checks described above.

## Decisions represented

- FC-02, FC-05, FC-11 and FC-12 are owner-approved principles.
- FC-03 and FC-10 are synthetically validated within Phase 2B scope.
- FC-08 and the 64-window cap remain provisional.
- FC-01, FC-04, FC-06, FC-07 and FC-09 remain implementation-specification open.
- Reference orientation only is an owner-approved initial policy; no reverse-complement invariance claim is permitted.
- No qualified specialist review is invented or recorded.

## Dataset and training conclusion

The 1,000-record manifest is intact, but it is not a ready 1,000-record training set. The correct planned roles remain 600 training, 200 validation and 200 sealed test. Only 20 training-pilot records are acquired, none is established eligible, and 980 assemblies are outstanding. No classifier or k-mer baseline has been fitted and no biological metric exists.

## Execution exclusions confirmed

No sequence processing, biological embedding, tokenizer/model load, GPU use, classifier fitting, baseline evaluation, CKKS key/operation, biological prediction, sealed-test access, dependency change, external request, Git mutation or change outside the Phase 3D report directory occurred.
