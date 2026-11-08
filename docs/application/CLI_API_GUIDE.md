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
```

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
