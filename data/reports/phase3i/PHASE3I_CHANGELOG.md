# Phase 3I changelog

Date: 2026-11-07

## Added

- Isolated `.venv-ckks` runtime with verified TenSEAL 0.3.18 and NumPy 2.4.6 wheels.
- Hash-pinned CKKS dependency lock.
- Versioned synthetic CKKS request/response protocol and length-framed local transport.
- Client context/key generation, public-context serialization, encryption and decryption.
- Public-context-only server evaluator and one-shot ephemeral loopback process.
- Deterministic synthetic 768-dimensional benchmark and three-repetition receipt.
- Eight focused privacy tests.
- Phase 3I technical and phase-closure reports.

## Changed

- Ignored the isolated `.venv-ckks` directory.
- Updated the read-only application adapter to validate the Phase 3I receipt.
- Updated the Privacy Architecture view and smoke assertions for synthetic CKKS success.
- Updated the directly affected application privacy-status test.

## Preserved

- Existing `.venv` and inference dependency lock.
- Phase 3E governance records and readiness blocker.
- Phase 3F evidence history and administrative behavior.
- Phase 3G and Phase 3H historical reports.
- Phase 3H GET-only service boundary.
- Biological classifier `NOT_TRAINED`, biological result `NO_RESULT`, and sealed-test protections.
- Git branch, remote, index and history.

## Not implemented

- Biological representations, model weights, predictions or classifier training.
- Production CKKS endpoint or biological privacy integration.
- Authentication, TLS, persistent keys, rotation/revocation or secure-erasure controls.
