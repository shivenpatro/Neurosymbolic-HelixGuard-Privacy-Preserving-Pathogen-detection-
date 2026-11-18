# HelixGuard v2: corrected publication data sheet

Publication revision, 13 November 2026. Supersedes interpretation in `V2_DATA_SHEET.md`; original manifests, receipts and historical documents remain unchanged. Current performance is in the corrected model card.

## Sources, labels and sampling

The bacterial target is PathogenFinder2's operational human-context pathogenic capacity, not clinically adjudicated patient outcomes. Partitions 1-4 contain 16,944 records (13,038 positive/3,906 negative), across 745 genera. The separate 2024-strain file supplies the 200-record holdout. Both come from a broad shared resource; source-file separation does not establish biological independence.

A seeded genus/label ranking selected 9,200 candidates (6,400 positive/2,800 negative, 719 genera), using assembly metadata: current status, taxonomy check not failed, 0.5-13 Mb and at most 2,000 contigs. After 39 similarity and 94 ambiguity exclusions, 9,067 remained. Active development is 7,952, not 9,200 or 8,552.

| Role | n | P/N | Use |
|---|---:|---:|---|
| Training | 5,600 | 3,920/1,680 | Fitting; 421 genera |
| Selection | 1,200 | 656/544 | Variant/epoch; genus-disjoint from training |
| Unseen calibration | 552 | 260/292 | Head choice and calibration/policy; genus-disjoint |
| Seen calibration | 600 | 454/146 | Calibration/policy; group-disjoint |
| Unused retained | 1,115 | 1,035/80 | Not fitted; included in post hoc audit reference |
| Separate holdout | 200 | 144/56 | Original one-time comparison, 84 genera |

Groups connect shared BioSamples, species/strain identifiers, exact sequence hashes or sketch-estimated ANI >=0.98. Active roles share no groups. Training and unused may share groups; unused is not an evaluation role. Labels remain associated with taxonomy and sampling source.

## Protocol and independence

The protocol records development amendments. Actual pooled calibration is 1,152, not the planned 1,200. Role/seal receipts retain configuration hash `c29f964a8f62948882d7cf176969934bd8bc6f49a5a69800d36f0fe9beb715e1`; later training/holdout files bind amended hash `406a4b4223e5f542f3a56dd1ba8ed1721815a8160d1aca8b2192936f19d17800`. Receipts use 16 training windows despite an older eight-window protocol passage. This chronology is disclosed, not rewritten.

The holdout excludes v1 accession matches and was locally hash-sealed before v2 inference. Hashes do not establish external custody, prospective validation or absence of near relatives. Head choice consulted unseen calibration. Original full-holdout bootstrap groups were not class-stratified despite the protocol; the deviation is retained.

## Corrected post hoc audit

`data/reports/post_hoc_corrections/overlap_audit.json` corrects missing-edge zeros and shared-hash ownership. Maximum containment^(1/31) is a sketch ANI estimate, not exact whole-genome alignment ANI. Against **all 9,067 retained development records, including 1,115 unused**, the holdout partition is 52 below 0.95, 30 at 0.95 to below 0.98, and 118 at least 0.98 (P/N: 33/19, 25/5, 86/32). Against training alone it is 82/30/88. Do not interchange references.

The old 78-record "novel" subset did not prove estimated ANI below 0.95; 28 have a retained-development neighbour at least 0.95. Under estimated ANI >=0.99 and containment >=0.90, 312 active development and two holdout records match v1 training. Cross-role checks find no selection/calibration record at least 0.98 to training; five selection, zero unseen and 302 seen-calibration records reach 0.95.

Groups, models, thresholds and original results were not regenerated. Strata are post hoc descriptive analyses; they do not restore a confirmatory novelty guard. Corrected familiarity can change tiers; old holdout tier accuracies are withdrawn without a new tier evaluation.

## Separate exploratory pilots

Virus labels are human-host association in Virus-Host DB after phage/unclassified-family removal. Missing association is incomplete knowledge. Fungal labels use a project-curated list drawing on WHO priorities and other established species information; absence from WHO's list is not a negative label. Larger published resources exist, so the small project sets do not establish global dataset scarcity.

Virus primary n=384 (155/229), vertebrate-negative subset n=307 (155/152), 6,000-base sensitivity n=286 (128/158); fungi n=52 (24/28). The frozen base encoder, without the bacterial adapter, feeds a fixed class-balanced ridge head. Evaluation holds out whole virus families or fungal genera. Corrected subset rows fit/evaluate within each subset.

Current evidence: `data/reports/pilot/pilot_permutation_null_post_hoc.json`. The earlier shared per-clade random-label null is superseded. Global within-subset permutations preserve total class counts and repeat cross-validation; actual draws are 100 or 200 per row. Exchangeability is an assumption, not established by holding out clades. P-values are exploratory and unadjusted. No new permutations were run for this publication revision. Viral/fungal app routes remain disabled.

## Access and limits

Source accessions, versions, acquisition receipts, roles and hashes remain under `data/manifests/v2/`. Genome archives, embeddings and weights are locally cached and ignored by Git. Code licensing does not clear every underlying dataset for redistribution; no public data/weight URL or blanket permission is asserted. Resolve access and venue-specific anonymity before submission.

Source noise, imbalance, close relatives, taxonomy shortcuts and small negative strata limit interpretation. The system does not establish disease, clinical resistance or mechanism activity. Main tables, supplement and corrected documents describe the same frozen experiment and separate later audits.
