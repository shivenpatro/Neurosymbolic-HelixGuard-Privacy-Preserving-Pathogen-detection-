# HelixGuard bacterial research analysis

- Analysis ID: `review3-ab5-GCF_000006745.1-v1`
- Record: `ab5-GCF_000006745.1-cholera-toxin-evidence-demo`
- Route: `VALIDATED_BACTERIAL_ROUTE`
- Disposition: `INCOMPLETE_EVIDENCE_REVIEW`
- Human review required: **true**

## Neural and encrypted scoring

- Model channel: `NO_RESULT` (not run; this is never a negative result)
- Calibration: `NOT_CALIBRATED`
- Uncertainty: `NOT_AVAILABLE`
- CKKS status: `NOT_RUN`

## Biological evidence and formal verification

- Evidence status: `SOURCE_BOUND_COMPLETE`
- Evidence events: `16`
- PDA status: `FORMALLY_COMPLETE`
- PDA rule: `bacteria.ab5.cholera-toxin.vibrio-cholerae-n16961.ncbi-pgap.v1`
- Trace steps: `16`

## Limitations

- Research screening prototype; not a clinical diagnosis
- Evidence channel: source-supported cholera-toxin annotation evidence for the pinned assembly; it is not a pathogen label
- Model channel: NO_RESULT. No neural score exists for this assembly in this demonstration; NO_RESULT is never a negative result and the evidence channel does not substitute for it
- The CKKS channel was not run because there is no model score to encrypt
- Cholera toxin is one toxin mechanism; presence or absence says nothing about organism pathogenicity in general
- Single pinned reference genome (Vibrio cholerae O1 biovar El Tor str. N16961, NCBI PGAP release GCF_000006745.1-RS_2024_08_23); integration demonstration only, not generalization evidence. N16961 is not a PathogenFinder2 database record (accession/name search, zero hits); no similarity audit was performed
- PDA completeness is not a pathogen label

This output is a research screening artifact, not a clinical diagnosis.
