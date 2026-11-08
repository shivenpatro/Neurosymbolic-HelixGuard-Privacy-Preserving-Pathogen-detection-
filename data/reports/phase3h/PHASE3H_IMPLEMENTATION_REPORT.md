# Phase 3H Read-Only Frontend and Evidence System Integration

Date: 2026-11-07  
Repository: `D:\complete CSE\projects\capstone-final`  
Outcome: **COMPLETE — READ-ONLY LOCAL INTEGRATION**

## Scope and execution boundary

Phase 3H connected the existing vanilla frontend to repository-backed governance, evidence, privacy, limitation, and documentation views through a local read-only application service. The service is loopback-only, exposes only explicit GET allowlists, and does not provide mutation, biological inference, sequence processing, training, evaluation, cryptographic operations, or arbitrary filesystem access.

No genome archive or FASTA content was opened or processed. DNABERT-S and its tokenizer were not loaded. No embeddings, biological predictions, performance metrics, classifier weights, CKKS keys, or encrypted payloads were produced.

## Files created

- `src/helixguard/application/__init__.py`
- `src/helixguard/application/adapters.py`
- `src/helixguard/application/server.py`
- `tests/application/test_read_only_application.py`
- `docs/application/READ_ONLY_INTEGRATION.md`
- `data/reports/phase3h/PHASE3H_IMPLEMENTATION_REPORT.md`

## Files modified

- `frontend/index.html`
- `frontend/app.js`
- `frontend/styles.css`
- `frontend/README.md`
- `frontend/smoke-check.mjs`

No existing Phase 3E, Phase 3F, or Phase 3G source artifact was modified. No Git staging, commit, push, remote change, branch change, or history rewrite was performed.

## Implemented architecture

### Read-only application service

The Python standard-library service binds to `127.0.0.1` and serves a fixed frontend asset set plus explicit API and document routes. `ProjectDataService` uses a fixed source-path map and rejects startup when required local evidence is missing or malformed.

Allowed JSON endpoints:

- `GET /api/health`
- `GET /api/project-status`
- `GET /api/governance-summary`
- `GET /api/feature-contract`
- `GET /api/evidence-summary`
- `GET /api/evidence-demo`
- `GET /api/privacy-status`
- `GET /api/project-limitations`
- `GET /api/documents`

Markdown access is limited to `/documents/{document-id}` where `document-id` is present in the service's explicit allowlist. Static access is limited to `/`, `/index.html`, `/styles.css`, and `/app.js`.

POST, PUT, PATCH, DELETE, HEAD, and OPTIONS are rejected with HTTP 405. Query strings, path traversal, backslash paths, unknown APIs, arbitrary document identifiers, and arbitrary static paths are rejected. Request logs record status codes without recording raw paths or query values.

### Source integration

The adapters reuse existing Phase 3E governance and Phase 3F evidence components rather than reimplementing their validation rules:

- Phase 3E governance summary and versioned metadata registers supply dataset readiness, split, provenance, eligibility, quarantine, leakage, and feature-contract views.
- Phase 3F `EvidenceValidator` and `AuditTrail` supply the synthetic evidence findings and finite-state review history.
- Phase 3G documentation supplies the privacy dependency and implementation status.
- Existing model validation records supply the boundary between the available pretrained encoder evidence and the untrained downstream classifier.

Response schemas are checked before serialization. Unknown or unavailable model output remains `NO_RESULT`; it is never interpreted as a negative prediction.

### Frontend integration

The five existing navigation sections remain present:

1. Overview
2. Dataset Governance
3. Evidence & Review
4. Privacy Architecture
5. Research Documentation

The frontend fetches only fixed same-origin endpoints. It has explicit loading and error states and does not substitute invented fallback data if the local service is unavailable.

The interface now displays:

- Governance readiness `BLOCKED`.
- Classifier status `NOT_TRAINED`.
- Biological evaluation `NOT_AVAILABLE`.
- Model result `NO_RESULT`.
- Proposed/acquired/outstanding counts of 1,000 / 20 / 980.
- Original train/validation/sealed-test split of 600 / 200 / 200.
- Provenance states of 19 `NOT_VERIFIED` and one `REVIEW_REQUIRED` record.
- Zero records established as eligible biological training evidence.
- The quarantined accession and its recorded review status.
- Known taxonomy overlap receipts without weakening the sealed-test boundary.
- Six still-open feature-contract implementation topics.
- Phase 3F synthetic typed-evidence scenarios and their review-state history, all visibly marked `DEMONSTRATION DATA`.
- Phase 3G status `BLOCKED_DEPENDENCY_UNAVAILABLE`, with CKKS operations and application integration identified as unimplemented.
- Allowlisted local research documentation and current claim limitations.

No biological mock prediction or biological performance value is displayed. The downloadable demonstration report contains only explicitly synthetic Phase 3F demonstration evidence.

## Security and failure behavior

The local service returns restrictive headers including:

- Content Security Policy with same-origin connections and `frame-ancestors 'none'`.
- `X-Content-Type-Options: nosniff`.
- `X-Frame-Options: DENY`.
- `Referrer-Policy: no-referrer`.
- Restrictive Permissions Policy.
- Same-origin resource policy.
- `Cache-Control: no-store`.

Missing or invalid required evidence produces an explicit service error. Unknown routes produce 404, disallowed methods produce 405, and malformed or unsafe paths are rejected rather than normalized into an allowed route.

## Verification performed

### Focused Python integration tests

Command:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests\application -v
```

Result: **PASS — 10/10 tests** in 2.384 seconds.

Covered behaviors:

- Health and project-status schemas.
- Governance output matching Phase 3E sources.
- Evidence output matching direct Phase 3F validator execution.
- Evidence output matching the existing Phase 3F CLI result.
- Privacy and no-result statuses.
- Explicit handling of missing and corrupt sources.
- Actual loopback HTTP GET-only behavior, route allowlists, and security headers.
- Traversal and arbitrary-document rejection.
- Source-register and review-history hash stability across requests.
- Static frontend and allowlisted-document serving.

The first loopback test attempt inside the restricted command sandbox failed with Windows socket error 10013. The same focused test was rerun with approved local-loopback execution and passed. No external network access was used.

### Frontend checks

Commands:

```powershell
node --check frontend\app.js
node frontend\smoke-check.mjs
```

Results:

- JavaScript syntax: **PASS**.
- Structural smoke check: **PASS**.
- Five navigation targets: **PASS**.
- DOM target uniqueness and fixed same-origin endpoints: **PASS**.
- Claim boundaries and demonstration-data labels: **PASS**.

### Running-service and browser smoke check

The service was started on `http://127.0.0.1:4173/`. Health, project status, page delivery, and CSP headers were checked against the running service. A browser smoke check visited the five navigation sections and visibly confirmed the overview, governance, evidence, privacy, and documentation integrations. The temporary service was then stopped.

## How to run

From the repository root:

```powershell
.\.venv\Scripts\python.exe -B src\helixguard\application\server.py --port 4173
```

Then open `http://127.0.0.1:4173/` locally.

## Acceptance-criteria assessment

- Existing five-section frontend preserved: **PASS**.
- Repository-backed governance display: **PASS**.
- Actual evidence and synthetic demonstration evidence separated: **PASS**.
- Phase 3G privacy status represented without operational claims: **PASS**.
- Model unavailable state represented as `NO_RESULT`: **PASS**.
- Loopback-only GET service and explicit allowlists: **PASS**.
- No arbitrary filesystem or mutation endpoint: **PASS**.
- Security and failure behavior tested: **PASS**.
- Sealed-test boundary preserved: **PASS**.
- No biological execution or model training: **PASS**.
- No Git-state mutation: **PASS**.

## Remaining gaps and limitations

- Dataset governance remains `BLOCKED`; the 20 acquired pilot records are not established as eligible biological training evidence.
- The downstream classifier remains `NOT_TRAINED`; biological evaluation remains `NOT_AVAILABLE`.
- The six open feature-contract topics remain unresolved and are not implemented by this interface.
- The symbolic engine remains an administrative/synthetic evidence demonstration, not biological inference.
- The CKKS dependency is unavailable and no encryption operation or client/server privacy flow is implemented.
- This is a local research console, not an authenticated, TLS-protected, production deployment.
- Browser verification was a focused smoke check, not a full accessibility conformance or cross-browser test suite.

## Recommended next phase

Phase 3I should be a separately authorized **read-only application hardening and reproducible packaging phase**: formal accessibility testing, cross-browser checks, deterministic local packaging/startup documentation, schema/version compatibility checks, and an owner review of all user-facing scientific claims. It should not begin biological processing, classifier training, test-set evaluation, or CKKS implementation unless those activities receive their own explicit authorization and prerequisites are satisfied.

