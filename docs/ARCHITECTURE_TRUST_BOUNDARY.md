# HelixGuard bacterial v1 architecture and trust boundary

```mermaid
flowchart LR
  subgraph C[Trusted local client]
    A[Validated bacterial FASTA] --> B[Frozen 16-window selector]
    B --> D[Frozen DNABERT-S encoder]
    D --> E[768-dimensional mean-pooled vector]
    E --> F[CKKS encryption]
    K[Secret key] --> F
    J[PGAP GFF3 or AMRFinderPlus TSV] --> P[Typed evidence adapter]
    P --> Q[PDA + FSM + flat + stack-disabled]
  end
  F -->|ciphertext + public evaluation context| S
  subgraph H[Separate loopback scorer process]
    S[Encrypted fitted linear head] --> T[Encrypted logit]
  end
  T --> U[Client decryption]
  U --> R[Conservative reconciliation]
  Q --> R
  R --> O[Schema-valid review-required report]
```

## Boundary properties

The trusted process owns the sequence, frozen encoder, plaintext embedding,
secret key, decrypted score, evidence adapters and report assembly. The scorer
receives only ciphertext, the public/evaluation CKKS context, parameter and
feature versions, the fitted linear head identity and non-secret request
metadata. It does not receive FASTA, plaintext embeddings, the secret key or a
decrypted result.

The browser and CLI call the same `BacterialAnalysisPipeline`; both persist the
same JSON and Markdown report formats. Raw FASTA is not persisted by default.
Virus and fungus inputs terminate as `DISABLED_BY_SCOPE`.

## Scientific boundary

CKKS establishes measured numerical fidelity for encrypted linear scoring, not
model accuracy or end-to-end clinical privacy. The evidence channel verifies
source-bound formal structure; it does not prove biological causality. Every
neural score is raw and uncalibrated, every result requires review, and no
output is a clinical diagnosis.
