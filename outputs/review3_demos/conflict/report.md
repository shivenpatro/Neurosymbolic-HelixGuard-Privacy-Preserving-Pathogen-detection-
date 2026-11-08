# HelixGuard bacterial research analysis

- Analysis ID: `review3-conflict-GCF_902386685.1-v1`
- Record: `review3-conflict-GCF_902386685.1`
- Route: `VALIDATED_BACTERIAL_ROUTE`
- Disposition: `CONFLICT_REVIEW`
- Human review required: **true**

## Neural and encrypted scoring

- Model release: `capstone-dnabert-s-logistic-v1`
- Raw probability: `0.10693674602070082`
- Threshold decision: `NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT`
- Calibration: `NOT_CALIBRATED`
- Uncertainty: `NOT_AVAILABLE`
- CKKS status: `SUCCESS`
- CKKS prediction agreement: `True`

## Biological evidence and formal verification

- Evidence status: `SOURCE_BOUND_ACCESSION_MISMATCH`
- Evidence events: `21`
- PDA status: `FORMALLY_COMPLETE`
- PDA rule: `bacteria.t3ss.spi1.ncbi-pgap.v1`
- Trace steps: `21`

## Limitations

- Research screening prototype; not a clinical diagnosis
- The frozen logistic probability is not calibrated
- PDA completeness is not a pathogen label
- Deliberately constructed conflict: the real neural record and real T3SS package belong to different accessions; this is not a naturally observed contradiction
- T3SS PDA completeness is evidence-structure validation, not a pathogen label

This output is a research screening artifact, not a clinical diagnosis.
