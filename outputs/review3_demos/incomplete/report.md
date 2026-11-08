# HelixGuard bacterial research analysis

- Analysis ID: `review3-incomplete-GCF_002242285.1-v1`
- Record: `smoke-GCF_002242285.1`
- Route: `VALIDATED_BACTERIAL_ROUTE`
- Disposition: `INCOMPLETE_EVIDENCE_REVIEW`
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

- Evidence status: `NOT_COMPLETE`
- Evidence events: `20`
- PDA status: `INCOMPLETE`
- PDA rule: `bacteria.t3ss.spi1.ncbi-pgap.v1`
- Trace steps: `20`

## Limitations

- Research screening prototype; not a clinical diagnosis
- The frozen logistic probability is not calibrated
- PDA completeness is not a pathogen label
- Derived perturbation of the real T3SS package: all cytoplasmic ATPase events were removed to test incomplete-bundle rejection
- T3SS PDA completeness is evidence-structure validation, not a pathogen label

This output is a research screening artifact, not a clinical diagnosis.
