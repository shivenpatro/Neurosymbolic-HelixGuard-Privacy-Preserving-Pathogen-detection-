# HelixGuard localhost application integration

**Version:** `helixguard-local-application-v2`  
**Binding:** `127.0.0.1` only  
**Analysis mutation:** report files only; raw FASTA is not persisted by default

## Active and historical surfaces

The browser uses the bounded bacterial `POST /api/v2/analyses` route and allowlisted report retrieval. `POST /api/v1/analyses` is also available. The Viruses and Fungi pages read a bundled copy of the aggregate results served by `GET /api/pilot-results`. Historical capstone, governance and evidence endpoints provide read-only context.

## Analysis data flow

`local browser` → `trusted Python application` → `frozen DNABERT-S encoder` →
`CKKS encryption` → `separate loopback fitted-head scorer` → `client decryption`
→ `evidence/PDA reconciliation` → `strict report`

The scorer receives ciphertext, a public/evaluation context, parameter and
head identifiers, and request metadata. It does not receive FASTA, a plaintext
embedding, the secret key or the decrypted score. This is a measured local
privacy-boundary demonstration, not production network security.

## Input and filesystem boundary

The JSON request is capped at 64 MiB, accepts FASTA text rather than a server
path, validates unique identifiers and IUPAC DNA, and rejects unknown fields.
Optional GFF3 and AMRFinderPlus TSV evidence is parsed from the request.

Analysis IDs are UUID/allowlisted identifiers rather than arbitrary paths.
Only validated JSON/Markdown reports are written beneath the configured report
root. Logs do not include sequence text, plaintext embeddings or keys.

## Failure behavior

Invalid requests return structured 400/413/422 responses. Missing analysis IDs
return 404. Pipeline failures return a structured error without inventing a
biological result. Virus and fungus requests return `DISABLED_BY_SCOPE`.

v1 reports `NOT_CALIBRATED` and `uncertainty_status: NOT_AVAILABLE`. v2 includes calibration and bootstrap-head disagreement. Both report `requires_review: true`.

## Deployment boundary

This is a localhost research prototype, not a production deployment. It lacks
authentication, TLS termination, multi-user isolation, malicious-server
verification, production telemetry and clinical validation. It must not be
exposed beyond loopback without a separate security design.
