# Capstone test access and sealing receipt

**Scope:** software-enforced scientific reproducibility procedure  
**Final evaluation time:** 2026-11-08T03:27:46Z  
**Available held-out population:** 188 partition-5 assemblies  
**Evaluation count:** one completed output; evaluator now refuses overwrite  
**Post-test tuning permitted:** no

## Frozen identities before evaluation

| Artifact | SHA-256 |
|---|---|
| Training configuration | `119a66915a0f38579dbe06c5a56bd6728562a6cc13433ce164af7f6e60ff21ea` |
| Development training receipt | `494fe64b37c980fda0d5e130a4fcbfa72579b79b08c06a796052337909fad640` |
| DNABERT-S fitted head | `09e6fbf6ba49513c0f7a5bc7e476f26c0d627b6d8efc05b6e232ffeb363d344b` |
| 6-mer fitted head | `07f2ae95bd7d14ff3a7d1315076b20c696025e9ffd71c38d735ccadc9614be4d` |
| Test DNABERT feature receipt | `468820e9dc20b7e47a75cf3a834489917caff713f520dab8074d2aa8ae465f05` |
| Test 6-mer feature receipt | `9ea521dde22895f0311ae82b6959e2b272b138c106b8a87874b0c882fbac2e1a` |

## Outputs

| Artifact | SHA-256 |
|---|---|
| Final evaluation receipt | `9775461e2ab825cae72f05cfc7479a1dfdb89c67afec3001b109d47d1464205f` |
| Test predictions | `605c47a14f2ea485d586f9261a56ce73f17f409985638d39a0fef77916b3673a` |

The evaluator checks that development training status is
`DEVELOPMENT_TRAINING_COMPLETE_TEST_NOT_ACCESSED`, applies the frozen train-only
normalization, weights and validation-selected thresholds, and creates a new
output directory. A second invocation was tested and stopped with:

`final evaluation output already exists; one-time evaluation will not overwrite`

## Scientific purpose

This receipt establishes file identity, frozen configuration, one-time output
creation and overwrite refusal for the capstone run. These controls prevent
accidental test-set reuse or silent result replacement and support reproducible
reporting.

