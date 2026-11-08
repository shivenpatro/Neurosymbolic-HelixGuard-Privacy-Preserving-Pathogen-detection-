# Metadata reconciliation and relationship review

**Version:** helixguard-pretraining-governance-v1-2026-11-07  
**Scope:** metadata only; no sequence/archive access  
**Outcome:** exact one-to-one reconciliation; human and specialist decisions remain open

## Reconciliation

- Original manifest: 1,000 records; SHA-256 `192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a`.
- Exact requested accession/version matches: 1,000.
- Unmatched or duplicate/non-unit matches: 0.
- Current accession/version differences: 12; originals preserved in `accession_version_review.csv`.
- Assembly status: current 928, suppressed 67, previous 5.
- Taxonomy check: OK 902, Failed 29, Inconclusive 46, NOT_REPORTED 23.
- Actionable review queue: 148 records; no automatic label, accession, split or eligibility change.

## Relationships

- Original metadata component IDs: 1,000 distinct; zero cross-split components and zero recorded component-label conflicts.
- Identical BioSample IDs across splits: 0.
- Cross-split BioProject groups: 32, covering 238 assembly memberships. Every group is reviewable; none is automatically treated as the same isolate.
- Cross-split NCBI taxonomy IDs: 195, 550, 33038, 40324, 61645.
- Sequence-homology independence: NOT ASSESSED.

## Governance interpretation

Metadata location is not acquisition, provenance verification, source-terms clearance, phenotype validation, homology assessment or eligibility. The 20 acquired records retain their existing provenance states, including the quarantine of `GCF_000176475.1`; 980 records remain `NOT_ACQUIRED`. No eligibility promotion occurred.
