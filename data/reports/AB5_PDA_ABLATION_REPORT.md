# AB5 cholera-toxin (ctxAB) PDA evidence and ablation report

**Assembly:** `GCF_000006745.1` (Vibrio cholerae O1 biovar El Tor str. N16961)  
**BioSample:** `SAMN02603969`  
**Annotation:** `GCF_000006745.1-RS_2024_08_23` / PGAP `6.8`  
**Rule:** `bacteria.ab5.cholera-toxin.vibrio-cholerae-n16961.ncbi-pgap.v1` version `1.0.0`  
**Scope:** single-genome research demonstration of source-supported cholera-toxin annotation evidence

## Result

The real NCBI PGAP annotation bundle is **FORMALLY_COMPLETE** under the pinned cholera-toxin
(AB5) hierarchy rule. The verifier processed 16 events and reached a
maximum stack depth of 5
(record, contig, source-bounded CTXphi region, ctxAB locus, mechanism).

This verifies the internal evidence hierarchy only. It is **not** a pathogen label, not a
clinical diagnosis, and says nothing about organism pathogenicity in general.

## Source custody

- NCBI source package SHA-256: `35291bccc336fbe790020cd8d79062c3ca1f3635d0fefdc4aa01c56d1bc29c36`
- GFF3 SHA-256: `a3252c0a42340352dd20e9d834746a14d8f75279b95150af014ebb5a3d3edbfd`
- Role mapping SHA-256: `970f1acdb11f186821d680cdb32578ea755495efababe582102e774613b07270`
- Rule pack SHA-256: `bf280ababf2901fc8247276399b129dc71f3ba575a4a8070c57bd0f1148294f7`
- Retrieval: `2026-11-09T22:33:33+05:30` (last-write time of the pinned zip in the workspace. The package pre-existed this build, so the original download time cannot be independently re-established; it is verified by re-download below.)
- Verification re-download: members identical to the pinned zip = `True`
- Coordinates: 1-based inclusive (GFF3); contig `NC_002505.1`
- ctxAB locus: 1566967–1568114
- Source-bounded CTXphi region: 1566967–1569702
  (union of the mapped ctxA/ctxB/zot/ace CDS; derived by HelixGuard, **not** a curated prophage boundary)

## Exact annotation-to-role bindings

AB5 = one A subunit plus a B-subunit homopentamer assembled from one ctxB protein. The five
B subunits are **not** encoded as five gene annotations.

| Gene | Role | Locus tag | Protein | Coordinates | Exact PGAP product |
|---|---|---|---|---:|---|
| ctxB | receptor_binding_b_subunit | VC_RS07050 | WP_000593522.1 | 1566967–1567341 (-) | cholera enterotoxin binding subunit CtxB |
| ctxA | catalytic_a_subunit | VC_RS07055 | WP_001881225.1 | 1567338–1568114 (-) | cholera enterotoxin catalytic subunit CtxA |
| zot | ctx_phage_context | VC_RS07060 | WP_000021616.1 | 1568213–1569412 (-) | zonula occludens toxin ZOT |
| ace | ctx_phage_context | VC_RS07065 | WP_000979342.1 | 1569409–1569702 (-) | accessory cholera enterotoxin |

Genome-wide scan: CDS per symbol = {'ctxA': 1, 'ctxB': 1, 'zot': 1, 'ace': 1}.

## Ablation matrix

Row 1 is real annotation evidence. All other rows are **synthetic perturbations** of that bundle,
used only to test verifier behaviour. Last column: finding codes raised by the full PDA.

| Case | Flat rules | FSM | Full PDA | Stack disabled | Full-PDA finding codes |
|---|---|---|---|---|---|
| Real complete bundle (ctxA, ctxB, zot, ace) | FORMALLY_COMPLETE | FORMALLY_COMPLETE | FORMALLY_COMPLETE | FORMALLY_COMPLETE | - |
| Synthetic: supportive zot/ace removed (real A+B only) | FORMALLY_COMPLETE | FORMALLY_COMPLETE | FORMALLY_COMPLETE | FORMALLY_COMPLETE | - |
| Synthetic: missing ctxA | INCOMPLETE | INCOMPLETE | INCOMPLETE | INCOMPLETE | BIO-PDA-022 |
| Synthetic: missing ctxB | INCOMPLETE | INCOMPLETE | INCOMPLETE | INCOMPLETE | BIO-PDA-022 |
| Synthetic: ctxB event carries a different accession | FORMALLY_COMPLETE | FORMALLY_COMPLETE | VIOLATION | FORMALLY_COMPLETE | BIO-PDA-022, BIO-PDA-023 |
| Synthetic: ctxB event on another contig | FORMALLY_COMPLETE | FORMALLY_COMPLETE | VIOLATION | FORMALLY_COMPLETE | BIO-PDA-022, BIO-PDA-024 |
| Synthetic: ctxA moved outside the ctxAB locus (inside CTXphi region) | FORMALLY_COMPLETE | FORMALLY_COMPLETE | VIOLATION | FORMALLY_COMPLETE | BIO-PDA-022, BIO-PDA-025 |
| Synthetic: second ctxA annotation | FORMALLY_COMPLETE | FORMALLY_COMPLETE | VIOLATION | FORMALLY_COMPLETE | BIO-PDA-026 |
| Synthetic: five ctxB gene annotations (wrong AB5 encoding) | FORMALLY_COMPLETE | FORMALLY_COMPLETE | VIOLATION | FORMALLY_COMPLETE | BIO-PDA-026 |
| Synthetic: ctxA from a database the rule does not allow | INCOMPLETE | INCOMPLETE | VIOLATION | INCOMPLETE | BIO-PDA-013, BIO-PDA-022 |
| Synthetic: MECHANISM_END and CLUSTER_END missing | FORMALLY_COMPLETE | FORMALLY_COMPLETE | VIOLATION | VIOLATION | BIO-PDA-019, BIO-PDA-021 |
| Synthetic: ctxA/ctxB coordinates swapped (order violated) | FORMALLY_COMPLETE | FORMALLY_COMPLETE | VIOLATION | FORMALLY_COMPLETE | BIO-PDA-028 |

## Does the full PDA add anything over the flat comparator?

Yes, within this repository's comparator definitions. 6 synthetic hierarchy/relationship errors are accepted by the flat role-presence comparator, the FSM and the stack-disabled comparator but rejected by the full PDA. This supports the narrower claim that the full verifier enforces accession, contig, locus, cardinality and order relationships that the role-presence comparators do not check.

Cases accepted (`FORMALLY_COMPLETE`) by the flat comparator but rejected by the full PDA:
`synthetic_mixed_accession`, `synthetic_cross_contig_gene`, `synthetic_cross_locus_gene`, `synthetic_duplicate_ctxA`, `synthetic_five_ctxB_gene_copies`, `synthetic_incomplete_closure`, `synthetic_role_order_swap`.

Cases rejected by the full PDA but accepted by flat rules, FSM **and** stack-disabled comparators:
`synthetic_mixed_accession`, `synthetic_cross_contig_gene`, `synthetic_cross_locus_gene`, `synthetic_duplicate_ctxA`, `synthetic_five_ctxB_gene_copies`, `synthetic_role_order_swap`.

Caveat: the flat comparator is deliberately a role-name presence check (identical to the T3SS ablation). The hierarchy has fixed depth, so an equivalent hand-written checker with the same accession/contig/coordinate/cardinality/order tests would reject the same cases; this report does not prove that an unbounded stack is necessary. It also does not establish that the perturbations occur in real annotation data.

## Claim boundary

This receipt validates a source-supported cholera-toxin annotation hierarchy for one pinned assembly. It is not a pathogen label, clinical diagnosis, or an assertion about any other organism or toxin.
