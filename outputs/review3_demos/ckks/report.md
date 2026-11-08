# HelixGuard bacterial research analysis

- Analysis ID: `review3-ckks-GCF_002242285.1-v1`
- Record: `smoke-GCF_002242285.1`
- Route: `VALIDATED_BACTERIAL_ROUTE`
- Disposition: `EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW`
- Human review required: **true**

## Neural and encrypted scoring

- Model release: `capstone-dnabert-s-logistic-v1`
- Raw probability: `0.993099100101003`
- Threshold decision: `PATHOGEN_CAPACITY_HUMAN_CONTEXT`
- Calibration: `NOT_CALIBRATED`
- Uncertainty: `NOT_AVAILABLE`
- CKKS status: `SUCCESS`
- CKKS prediction agreement: `True`

## Biological evidence and formal verification

- Evidence status: `SOURCE_BOUND_COMPLETE`
- Evidence events: `21`
- PDA status: `FORMALLY_COMPLETE`
- PDA rule: `bacteria.t3ss.spi1.ncbi-pgap.v1`
- Trace steps: `21`

## Limitations

- Research screening prototype; not a clinical diagnosis
- The frozen logistic probability is not calibrated
- PDA completeness is not a pathogen label
- Real training-member Salmonella genome with its matching pinned NCBI PGAP T3SS package; integration demonstration only, not generalization evidence
- T3SS PDA completeness is evidence-structure validation, not a pathogen label
- CKKS fidelity compares the same real frozen embedding and fitted head; it does not validate biology

This output is a research screening artifact, not a clinical diagnosis.
