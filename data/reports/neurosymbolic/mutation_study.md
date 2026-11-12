# Hierarchical verifier mutation study

Real evidence bundles were corrupted in controlled, schema-valid ways. A mutant counts as detected when the verifier's status is not FORMALLY_COMPLETE. Benign rewrites must stay complete (any flag is a false alarm).

## Overall detection by error class

| Error class | FLAT_RULES | FSM | STACK_DISABLED | FULL_PDA |
|---|---|---|---|---|
| completeness | 13/13 (100%) | 13/13 (100%) | 13/13 (100%) | 13/13 (100%) |
| order_balance | 0/31 (0%) | 19/31 (61%) | 12/31 (39%) | 31/31 (100%) |
| hierarchy_binding | 4/100 (4%) | 4/100 (4%) | 4/100 (4%) | 100/100 (100%) |
| benign rewrites flagged (false alarms) | 0/12 (0%) | 0/12 (0%) | 0/12 (0%) | 0/12 (0%) |

## T3SS (Salmonella SPI-1)

Rule `bacteria.t3ss.spi1.ncbi-pgap.v1`, 21 events, unmodified stream status per verifier: {'FLAT_RULES': 'FORMALLY_COMPLETE', 'FSM': 'FORMALLY_COMPLETE', 'STACK_DISABLED': 'FORMALLY_COMPLETE', 'FULL_PDA': 'FORMALLY_COMPLETE'}.

| Error class | FLAT_RULES | FSM | STACK_DISABLED | FULL_PDA |
|---|---|---|---|---|
| completeness | 6/6 (100%) | 6/6 (100%) | 6/6 (100%) | 6/6 (100%) |
| order_balance | 0/16 (0%) | 12/16 (75%) | 4/16 (25%) | 16/16 (100%) |
| hierarchy_binding | 1/60 (2%) | 1/60 (2%) | 1/60 (2%) | 60/60 (100%) |
| benign flagged | 0/4 (0%) | 0/4 (0%) | 0/4 (0%) | 0/4 (0%) |

Mutants caught only by the full PDA: 59. Examples: gene_outside_region@6, gene_wrong_accession@6, gene_wrong_contig@6, gene_unlisted_source@6, gene_other_record@6, gene_outside_region@7.
Verifier finding codes raised by FULL_PDA: {'BIO-PDA-022': 13, 'BIO-PDA-012': 15, 'BIO-PDA-019': 8, 'BIO-PDA-021': 4, 'BIO-PDA-014': 33, 'BIO-PDA-013': 11, 'BIO-PDA-002': 11, 'BIO-PDA-008': 1, 'BIO-PDA-009': 2, 'BIO-PDA-016': 4, 'BIO-PDA-006': 1, 'BIO-PDA-007': 1, 'BIO-PDA-010': 1, 'BIO-PDA-011': 1, 'BIO-PDA-001': 1}

## AMR (E. faecalis lsa(A) control)

Rule `bacteria.amr.GCF_000147475.1.microbigge-control.v1`, 10 events, unmodified stream status per verifier: {'FLAT_RULES': 'FORMALLY_COMPLETE', 'FSM': 'FORMALLY_COMPLETE', 'STACK_DISABLED': 'FORMALLY_COMPLETE', 'FULL_PDA': 'FORMALLY_COMPLETE'}.

| Error class | FLAT_RULES | FSM | STACK_DISABLED | FULL_PDA |
|---|---|---|---|---|
| completeness | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) |
| order_balance | 0/6 (0%) | 2/6 (33%) | 4/6 (67%) | 6/6 (100%) |
| hierarchy_binding | 1/9 (11%) | 1/9 (11%) | 1/9 (11%) | 9/9 (100%) |
| benign flagged | 0/4 (0%) | 0/4 (0%) | 0/4 (0%) | 0/4 (0%) |

Mutants caught only by the full PDA: 8. Examples: gene_outside_region@5, gene_wrong_accession@5, gene_wrong_contig@5, gene_other_record@5, cluster_outside_region, region_wrong_accession.
Verifier finding codes raised by FULL_PDA: {'BIO-PDA-022': 10, 'BIO-PDA-012': 5, 'BIO-PDA-019': 8, 'BIO-PDA-021': 4, 'BIO-PDA-014': 3, 'BIO-PDA-013': 1, 'BIO-PDA-002': 1, 'BIO-PDA-008': 1, 'BIO-PDA-009': 2, 'BIO-PDA-016': 4, 'BIO-PDA-006': 1, 'BIO-PDA-007': 1, 'BIO-PDA-010': 1, 'BIO-PDA-011': 1}

## AB5 (V. cholerae ctxAB)

Rule `bacteria.ab5.cholera-toxin.vibrio-cholerae-n16961.ncbi-pgap.v1`, 16 events, unmodified stream status per verifier: {'FLAT_RULES': 'FORMALLY_COMPLETE', 'FSM': 'FORMALLY_COMPLETE', 'STACK_DISABLED': 'FORMALLY_COMPLETE', 'FULL_PDA': 'FORMALLY_COMPLETE'}.

| Error class | FLAT_RULES | FSM | STACK_DISABLED | FULL_PDA |
|---|---|---|---|---|
| completeness | 4/4 (100%) | 4/4 (100%) | 4/4 (100%) | 4/4 (100%) |
| order_balance | 0/9 (0%) | 5/9 (56%) | 4/9 (44%) | 9/9 (100%) |
| hierarchy_binding | 2/31 (6%) | 2/31 (6%) | 2/31 (6%) | 31/31 (100%) |
| benign flagged | 0/4 (0%) | 0/4 (0%) | 0/4 (0%) | 0/4 (0%) |

Mutants caught only by the full PDA: 29. Examples: gene_outside_region@7, gene_wrong_accession@7, gene_wrong_contig@7, gene_other_record@7, gene_outside_region@8, gene_wrong_accession@8.
Verifier finding codes raised by FULL_PDA: {'BIO-PDA-022': 15, 'BIO-PDA-012': 7, 'BIO-PDA-019': 8, 'BIO-PDA-021': 4, 'BIO-PDA-025': 4, 'BIO-PDA-023': 4, 'BIO-PDA-024': 4, 'BIO-PDA-013': 4, 'BIO-PDA-002': 4, 'BIO-PDA-026': 4, 'BIO-PDA-028': 1, 'BIO-PDA-027': 1, 'BIO-PDA-008': 1, 'BIO-PDA-009': 1, 'BIO-PDA-016': 3, 'BIO-PDA-006': 1, 'BIO-PDA-010': 1, 'BIO-PDA-011': 1, 'BIO-PDA-001': 1}
