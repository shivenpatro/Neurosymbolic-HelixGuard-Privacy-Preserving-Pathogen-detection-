# HelixGuard CLI and localhost API

This guide describes the bacteria-only non-training integration. It uses the
frozen DNABERT-S encoder, feature protocol, logistic head and threshold. It does
not retrain, recalibrate or tune the model.

## CLI

```powershell
helixguard analyze --fasta record.fna --metadata metadata.json --out output
helixguard analyze --fasta record.fna --metadata metadata.json --gff annotations.gff --out output
helixguard analyze --fasta record.fna --metadata metadata.json --amrfinder amr.tsv --out output
helixguard verify-report output\report.json
helixguard demo --case supported
helixguard demo --case conflict
helixguard demo --case incomplete
helixguard demo --case ckks
helixguard demo --case ab5
```

`--case ab5` is an evidence-only cholera-toxin demonstration for the pinned
*V. cholerae* N16961 assembly. It has no neural or CKKS channel (reported as
`NO_RESULT`); generate it with `tools\demo\run_ab5_demo.py`. See
`docs/evidence/AB5_CHOLERA_TOXIN_EVIDENCE_PACK.md`.

The process exits non-zero for invalid input, CKKS failure or a schema-invalid
report. `--gff` and `--amrfinder` are mutually exclusive.

Minimal metadata:

```json
{
  "record_id": "local-sample-001",
  "domain": "bacteria",
  "molecule_type": "DNA",
  "host_context": "human-associated research screen"
}
```

An accession must be a versioned `GCF_...` or `GCA_...` identifier. GFF3 T3SS
evidence additionally requires `annotation_metadata` and an explicit
`evidence_role_mapping`; product-name substring guessing is not accepted. An
AMRFinderPlus TSV requires software/database versions, export time and source
query under `annotation_metadata`.

## Local API

Start the service:

```powershell
& .\.venv\Scripts\python.exe -B .\src\helixguard\application\server.py --port 4173
```

Routes:

- `POST /api/v1/analyses`
- `GET /api/v1/analyses/{analysis_id}`
- `GET /api/v1/analyses/{analysis_id}/report.json`
- `GET /api/v1/analyses/{analysis_id}/report.md`
- `GET /api/pilot-results` serves saved viral and fungal cohort counts, AUROC values and 95% intervals.

The POST body is the strict `helixguard-analysis-request-v1` JSON object and is
limited to 64 MiB. Raw filesystem paths are not accepted. The server binds to
`127.0.0.1`, processes one synchronous analysis at a time, loads the encoder in
the trusted application process and delegates only encrypted fitted-head
evaluation to the loopback scorer process.

Raw FASTA, plaintext embedding and secret key are not sent to the scorer. Raw
FASTA is not persisted by default. Only schema-valid reports and hashes are
stored under an allowlisted analysis identifier.

## Output interpretation

Every active bacterial result contains `raw_probability`,
`threshold_decision`, `calibration_status: NOT_CALIBRATED`,
`uncertainty_status: NOT_AVAILABLE` and `requires_review: true`. T3SS and AMR
events are independent evidence channels. PDA completeness is never converted
into a diagnosis or a claim of clinical resistance.

Virus and fungus requests return `DISABLED_BY_SCOPE`; they do not silently use
the bacterial model.

## Release v2 (additive)

Release v2 is selected only by `--release v2` or `/api/v2/...`. Everything above
(v1 CLI, routes, schemas, reports) is unchanged and remains the default.

v2 uses DNABERT-S with the frozen LoRA adapter merged (fp32), a 64-window bank per
assembly, the mean of the window embeddings as the record vector, 21 linear heads
(1 primary + 20 bootstrap) evaluated over CKKS ciphertext, a temperature calibrator,
a FracMinHash familiarity check against the 5,600 training genomes, and an
exploratory confidence tier. The headline is a screening lean, not a diagnosis.

### CLI

```powershell
helixguard analyze --release v2 --fasta record.fna --metadata metadata.json --out output
helixguard analyze --release v2 --fasta record.fna --metadata metadata.json --amrfinder amr.tsv --out output
helixguard verify-report output\report.json     # dispatches on schema_version (v1 or v2)
```

`--gff`, `--amrfinder` and the metadata file work exactly as in v1 (the v1 evidence
and PDA code paths are reused unchanged). The command writes `report.json` and
`report.md`. The Markdown leads with the verdict line, then the confidence tier and
familiarity, then Model, Privacy (CKKS), Biological evidence and Limitations, with a
"research screening, not a diagnosis; expert review advised" ribbon.
`helixguard demo --release v2` exits with an error because no v2 demonstration
artifacts are generated.

The v2 pipeline needs the release in `outputs/v2_release/` (including
`selective_policy_exploratory15.json` and `familiarity_index.npz`). A missing or
modified artifact stops the analysis (fail closed). It uses CUDA when available;
on CPU it warns and a genome can take many minutes. The first call in a process
loads the encoder and the familiarity index (about 250 MB); later calls reuse them.

### API

```powershell
& .\.venv\Scripts\python.exe -B .\src\helixguard\application\server.py --port 4173
```

- `POST /api/v2/analyses` (body: the same `helixguard-analysis-request-v1` object as v1)
- `GET /api/v2/analyses/{analysis_id}` (same as `/report.json`)
- `GET /api/v2/analyses/{analysis_id}/report.json`
- `GET /api/v2/analyses/{analysis_id}/report.md`

Same conventions as v1: loopback only (`127.0.0.1`, and the v2 POST also rejects
non-loopback peers), 64 MiB body limit, `Content-Type: application/json`, raw FASTA
never persisted (only `report.json` and `report.md` are stored, under
`outputs/user_analyses_v2/{analysis_id}/`). v2 runs one analysis at a time: a second
concurrent POST gets `429 ANALYSIS_BUSY`. Invalid or unknown request fields return
`422`. Reports are validated against `docs/schemas/analysis_report_v2.schema.json`
and the strict validator in `helixguard.analysis.contracts_v2`.

Request:

```json
{"schema_version": "helixguard-analysis-request-v1", "record_id": "sample-1",
 "domain": "bacteria", "molecule_type": "DNA", "host_context": "human",
 "fasta_text": ">contig1\nACGT..."}
```

Response (abridged; a real report also contains `record`, `route`, `features`,
`evidence`, `pda`, `limitations` and `artifact_hashes`):

```json
{
  "schema_version": "helixguard-analysis-report-v2",
  "verdict": "PATHOGEN_CAPACITY_UNLIKELY",
  "input_guard": {"status": "OK", "usable": true, "total_bases": 5174581},
  "model": {"raw_logit": -2.7071, "raw_probability": 0.0626, "calibrated_probability": 0.1839,
            "calibrator_method": "TEMPERATURE_SCALING", "operating_threshold": 0.35, "head_count": 21},
  "uncertainty": {"semantics": "HEAD_BOOTSTRAP_DISAGREEMENT", "std": 0.0351,
                  "interval_5_95": [0.078, 0.182], "vote_agreement": 1.0, "heads_used": 20},
  "familiarity": {"band": "DISTANT", "nearest_training_containment": 0.0311,
                  "nearest_training_genus": "Shewanella"},
  "confidence": {"tier": "MEDIUM", "policy_is_exploratory": true},
  "ckks": {"status": "SUCCESS", "max_abs_logit_error": 3.5e-06, "server_secret_key_present": false,
           "fidelity_receipt_label": "BENCHMARK_ONLY_PLAINTEXT_COMPARISON"},
  "disposition": "INCOMPLETE_EVIDENCE_REVIEW",
  "requires_review": true
}
```

Unsupported input (below 500,000 or above 13,000,000 bases, or too little clean
A/C/G/T sequence) returns `verdict: NO_RESULT_INPUT_NOT_SUPPORTED`, the guard
message in `input_guard.reason`, `disposition: INPUT_NOT_SUPPORTED_NO_RESULT` and no
model, CKKS or score fields. Virus and fungus requests return `DISABLED_BY_SCOPE`
with the same no-result shape. NO_RESULT is never a negative result.

### Reading a v2 result

- `verdict`: `PATHOGEN_CAPACITY_LIKELY`, `_UNLIKELY` or `_UNCERTAIN`, from the
  calibrated probability and the exploratory selective policy cut-offs.
- `confidence.tier`: HIGH needs a decisive probability, agreeing bootstrap heads and
  a FAMILIAR or VERY_FAMILIAR genome; MEDIUM is the same for a DISTANT genome; LOW
  otherwise (always LOW for UNFAMILIAR genomes).
- `ckks`: the reported probability comes from the decrypted logits. The plaintext
  comparison (`max_abs_logit_error`, `decision_agreement`) is a benchmark-only
  fidelity receipt. The server never holds the secret key. The result is released
  only if the maximum logit error is below 1e-3.

### Limitations

- Research screening prototype; not a diagnosis. `requires_review` is always true.
- Generalisation to genera absent from training is limited and has not been independently validated. A DISTANT or
  UNFAMILIAR familiarity band means the verdict should not be relied on.
- Genus strongly predicts the label in the source data, so part of the signal is
  taxonomic rather than mechanistic.
- Head-bootstrap uncertainty measures disagreement between 20 heads trained on
  resampled data. It is not total uncertainty (it ignores encoder, data and label error).
- The confidence tier uses an exploratory selective policy (15% error cap, chosen
  after the pre-declared 10% cap found no valid setting) fitted on development data.
- Only bacterial DNA assemblies in the trained size range are supported.
- Annotation evidence (T3SS, AMR) and PDA completeness are separate channels and
  never become a pathogen label.
