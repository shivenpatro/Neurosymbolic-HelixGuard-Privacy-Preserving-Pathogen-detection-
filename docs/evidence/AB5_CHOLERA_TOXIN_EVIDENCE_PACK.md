# AB5 cholera-toxin (ctxAB) evidence pack

Status: `SUPPORTED_FOR_PINNED_RESEARCH_DEMO` for one assembly. A generic AB5 draft
(`DRAFT_REQUIRES_REVIEW`) exists but is not executable without an explicit `allow_draft` opt-in.

## What was pinned

| Item | Value |
|---|---|
| Assembly | `GCF_000006745.1` (RefSeq, ASM674v1), *Vibrio cholerae* O1 biovar El Tor str. N16961, BioSample `SAMN02603969` |
| Annotation | `GCF_000006745.1-RS_2024_08_23`, NCBI PGAP 6.8, released 2024-08-23 |
| Source package | `data/evidence/source_packages/GCF_000006745.1_annotation.zip`, SHA-256 `35291bcc…c29c36`; extracted next to it |
| GFF3 | `genomic.gff`, SHA-256 `a3252c0a…3edbfd` |
| Mapping | `configs/evidence/ab5_ctxab_GCF_000006745.1_mapping_v1.json` |
| Rule pack | `configs/evidence/ab5_ctxab_vibrio_cholerae_N16961_research_v1.json` |
| Generic draft | `configs/evidence/ab5_generic_draft_v1.json` |
| Receipt / events | `data/evidence/bundles/GCF_000006745.1_ab5_ctxab_{receipt,events}_v1.json` |
| Ablation report | `data/reports/AB5_PDA_ABLATION_REPORT.{json,md}` |

The package was downloaded with NCBI Datasets CLI v18.41 (`--include gff3,genome`). It was already
in the workspace when this pack was built, so the receipt records the zip's last-write time as the
retrieval time and states that basis. A fresh download on 2026-11-09 (22:55:58–22:56:13 +05:30)
contained six members whose SHA-256 values are identical to the pinned zip's members (the zip
container bytes differ only through archive metadata).

## How features were mapped

Mapping is by exact gene symbol and exact PGAP product string, plus locus tag, protein accession and
1-based inclusive coordinates. Nothing is inferred by substring. All CDS on both replicons were
scanned: `ctxA`, `ctxB`, `zot` and `ace` each occur exactly once, all on `NC_002505.1` (chromosome I).

| Gene | Role | Locus tag | Protein | Coordinates | Strand | Exact product |
|---|---|---|---|---|---|---|
| ctxB | `receptor_binding_b_subunit` | VC_RS07050 | WP_000593522.1 | 1566967–1567341 | − | cholera enterotoxin binding subunit CtxB |
| ctxA | `catalytic_a_subunit` | VC_RS07055 | WP_001881225.1 | 1567338–1568114 | − | cholera enterotoxin catalytic subunit CtxA |
| zot | `ctx_phage_context` (supportive) | VC_RS07060 | WP_000021616.1 | 1568213–1569412 | − | zonula occludens toxin ZOT |
| ace | `ctx_phage_context` (supportive) | VC_RS07065 | WP_000979342.1 | 1569409–1569702 | − | accessory cholera enterotoxin |

AB5 is one A subunit plus a B-subunit homopentamer assembled from the single ctxB protein. The rule
therefore requires exactly one ctxA and one ctxB gene annotation. Five ctxB gene copies are rejected
(`BIO-PDA-026`).

## Event hierarchy

`assembly record → contig (NC_002505.1, 1–2961149) → source-bounded CTXphi region (1566967–1569702)
→ ctxAB locus (1566967–1568114) → cholera-toxin mechanism → gene annotations`.

- The CTXphi region is the union of the mapped ctxA/ctxB/zot/ace CDS coordinates. It is derived by
  HelixGuard from the annotation and is **not** an independently curated prophage boundary.
- The ctxAB locus is the union of ctxA and ctxB. Required roles must lie inside it. The supportive
  `ctx_phage_context` role (zot, ace) is scoped to the enclosing region.
- Sixteen events; maximum stack depth 5.

## Rule-contract extensions (additive)

Existing T3SS/AMR rule packs and their behaviour are unchanged; every new field defaults to "off".

- `role_cardinality`: per-role `exact` or `min`/`max` (required roles need min ≥ 1).
- `constraints.same_accession`, `same_contig`, `same_locus`, `role_scope` (`locus` or `region`).
- `constraints.role_order` with basis `strand_aware_five_prime_coordinate`.
- `constraints.max_region_depth` (2 allows one sub-region inside the contig region).
- New finding codes: `BIO-PDA-023` accession, `-024` contig, `-025` locus/region, `-026`
  cardinality, `-027` mixed strand for ordered roles, `-028` order, `-029` nested region outside parent.
- New status `DRAFT_REQUIRES_REVIEW`; citations may carry an explicit `doi: null`.
- `build_pgap_mechanism_bundle` is the mechanism-independent builder. `build_pgap_t3ss_bundle` is a
  thin wrapper whose output is byte-identical to the stored T3SS events.

Order note: ctxA and ctxB are on the minus strand and overlap by 4 bp (1567338–1567341). Their
ascending start order is ctxB, ctxA. The rule orders by the 5′ coordinate in transcription direction
(end on the minus strand), which gives ctxA before ctxB, the ctxAB operon order.

## Limits

- Single-genome research demonstration. It shows an evidence hierarchy is verifiable for one pinned
  annotation, not that the rule generalises to other strains, other AB5 families or other annotation
  releases.
- Annotation evidence is not a pathogen label and not a clinical diagnosis.
- Cholera toxin is one toxin mechanism. Presence or absence of ctxA/ctxB says nothing about organism
  pathogenicity in general.
- N16961 is not part of the PathogenFinder2 training data. An accession/strain-name search of
  `data/source_metadata/METADATA_PF2DB.tsv` (21,180 lines) found zero hits for `N16961`,
  `GCF_000006745` and `GCA_000006745`. This is a name/accession check, not a sequence-similarity audit.
- No neural score exists for N16961 here. The `helixguard demo --case ab5` report marks the feature,
  model and CKKS channels `NOT_RUN` (NO_RESULT, never a negative result) and uses the disposition
  `INCOMPLETE_EVIDENCE_REVIEW`, so the evidence channel never stands in for a model decision. The
  wording used is "source-supported cholera-toxin annotation evidence".
- The flat comparator is a role-name presence check. The hierarchy has fixed depth, so a
  hand-written checker with the same accession/contig/coordinate/cardinality/order tests could reject
  the same cases. The ablation therefore shows that the full verifier enforces relationships the
  role-presence comparators do not, not that an unbounded stack is necessary.
- The perturbation cases in the ablation report are synthetic and labelled as such.

## Reproduce

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe tools\evidence\build_ab5_pda_evidence.py
.\.venv\Scripts\python.exe tools\demo\run_ab5_demo.py
.\.venv\Scripts\helixguard.exe demo --case ab5
.\.venv\Scripts\python.exe -B -m unittest discover -s tests\biological -v
```
