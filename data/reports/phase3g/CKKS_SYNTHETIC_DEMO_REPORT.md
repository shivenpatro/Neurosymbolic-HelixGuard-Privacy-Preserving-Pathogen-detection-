# CKKS synthetic demonstration report

**Date:** 7 November 2026, Asia/Calcutta  
**Demonstration status:** BLOCKED — GENUINE CKKS DEPENDENCY UNAVAILABLE  
**Encrypted computation performed:** NO  
**Secret keys generated:** NO  
**Biological input/model used:** NO

## 1. Environment inspected

| Item | Observed value |
|---|---|
| Python | 3.11.9 |
| Interpreter | `.venv/Scripts/python.exe` |
| Dependency lock | `environment/requirements-inference.lock.txt` |
| Lock description | Inference environment; header explicitly states no CKKS dependencies |
| TenSEAL module | NOT AVAILABLE |
| Pyfhel module | NOT AVAILABLE |
| OpenFHE module | NOT AVAILABLE |
| `seal` Python module | NOT AVAILABLE |
| Matching installed distributions | None found |

The inspection used local Python package metadata and `importlib.util.find_spec`. No external request or installation was performed.

## 2. Existing feasibility evidence

`PHASE0_MODEL_AND_CKKS_FEASIBILITY.md` identifies TenSEAL as a candidate and records that wheel availability is not an installed/tested runtime result. It also states that the local interpreter had no TenSEAL and that API compatibility, numerical range/scale, serialization, latency/memory and deployed scoring remained unresolved.

Phase 3G confirms that the current Python 3.11 virtual environment still has no genuine CKKS implementation. The existing lock intentionally covers inference and excludes CKKS dependencies.

## 3. Execution decision

The controlling Phase 3G instruction permits a synthetic numerical demonstration only when an appropriate existing CKKS dependency is available. Because none is installed:

- no `tools/privacy/ckks_synthetic_demo.py` was created;
- no ordinary encryption or plaintext arithmetic was substituted;
- no synthetic vector or linear parameters were evaluated and presented as CKKS;
- no key, context or ciphertext was generated;
- no homomorphic computation was performed;
- no numerical result was manufactured.

## 4. Demonstration configuration and results

| Field | Result |
|---|---|
| CKKS library/version | NOT AVAILABLE |
| Parameter set | NOT SELECTED / NOT TESTED |
| Synthetic input vector | NOT CREATED |
| Synthetic linear parameters | NOT CREATED |
| Plaintext reference | NOT AVAILABLE |
| Decrypted result | NOT AVAILABLE |
| Absolute/relative error | NOT AVAILABLE |
| Key generation runtime | NOT TESTED |
| Encryption runtime | NOT TESTED |
| Encrypted evaluation runtime | NOT TESTED |
| Decryption runtime | NOT TESTED |
| Ciphertext/context sizes | NOT TESTED |
| Actual homomorphic computation | NO |

## 5. Reproducibility of the blocker

These local read-only commands reproduce the availability check:

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -B -c "import importlib.util, json; print(json.dumps({n: importlib.util.find_spec(n) is not None for n in ['tenseal','Pyfhel','openfhe','seal']}, sort_keys=True))"
Select-String -Path environment\requirements-inference.lock.txt,environment\requirements-inference.in,environment\package_versions.json -Pattern 'tenseal|pyfhel|openfhe|homomorphic|microsoft-seal' -CaseSensitive:$false
```

Observed module probe:

```text
{"Pyfhel": false, "openfhe": false, "seal": false, "tenseal": false}
```

The dependency-record search produced no match.

## 6. Limitations

This report establishes only dependency unavailability in the inspected environment. It does not establish that any CKKS library is unsuitable, that a future parameter set is secure, that serialization is safe, or that the intended architecture preserves end-to-end genomic privacy. No numerical fidelity, runtime, memory, key-custody or two-process boundary has been tested.

## 7. Required future evidence

A separate authorized phase must review and pin a genuine CKKS dependency, hashes and licensing; install it into a dedicated environment; approve parameters; run ephemeral-key synthetic tests; verify that the server context lacks secret material; measure reference/decrypted error and runtimes; and perform negative context/dimension/serialization tests. Biological integration must remain separately gated.

