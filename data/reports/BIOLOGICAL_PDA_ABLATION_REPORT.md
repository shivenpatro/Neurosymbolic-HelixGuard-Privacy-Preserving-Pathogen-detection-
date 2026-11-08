# Biological PDA evidence and ablation report

**Generated:** 8 November 2026  
**Assembly:** `GCF_002242285.1`  
**BioSample:** `SAMN02737302`  
**Annotation:** `GCF_002242285.1-RS_2026_08_17` / PGAP `6.11`  
**Rule:** `bacteria.t3ss.spi1.ncbi-pgap.v1` version `1.0.0`

## Result

The real NCBI PGAP annotation bundle is **FORMALLY_COMPLETE** under the narrow,
pinned T3SS hierarchy rule. The verifier processed 21
events, bound all four required role classes and reached a maximum stack depth
of 4.

This verifies the internal evidence hierarchy only. It does **not** turn T3SS
presence into a pathogen label, establish clinical pathogenicity, or validate
all bacterial species.

## Source custody and reproducibility

- NCBI source package SHA-256: `9ee1d42e669bf858c89aab7fbe059062465e5b79dac6b150d34d4f0c9410db6c`
- GFF3 SHA-256: `9672b362bad2b1101d3b6a0702fd125bf6ec2815d625c50c00b8160d37742551`
- Role mapping SHA-256: `b6b3a17ead538156e0006808fc908704abfdb0773605678d214f41efa6425233`
- Rule pack SHA-256: `ad94d072c76582bc7e90b8981ff24d5715f8a24bbfc8888496feac704cc2daae`
- Coordinate system: 1-based inclusive, as supplied by GFF3
- Contig: `NZ_JAMF01000019.1`
- Cluster interval: 135414–163703

## Exact annotation-to-role bindings

| Gene | PDA role | Protein | Coordinates | Exact PGAP product |
|---|---|---|---:|---|
| invG | basal_body | WP_000848101.1 | 135414–137102 | type III secretion system outer membrane ring protein InvG |
| invA | export_apparatus | WP_000927220.1 | 138242–140299 | type III secretion system export apparatus protein InvA |
| invC | cytoplasmic_atpase | WP_000856766.1 | 140727–142022 | SctN family type III secretion system ATPase InvC |
| spaP | export_apparatus | WP_000526016.1 | 144354–145028 | SPI-1 type III secretion system export apparatus protein SpaP |
| spaQ | export_apparatus | WP_000342503.1 | 145054–145314 | SPI-1 type III secretion system export apparatus protein SpaQ |
| spaR | export_apparatus | WP_000498965.1 | 145318–146109 | SPI-1 type III secretion system export apparatus protein SpaR |
| spaS | export_apparatus | WP_000097717.1 | 146096–147166 | SPI-1 type III secretion system export apparatus protein SpaS |
| prgH | basal_body | WP_000450200.1 | 161179–162357 | type III secretion system inner membrane ring protein PrgH |
| prgI | needle_or_pilus | WP_000235228.1 | 162382–162624 | type III secretion system needle filament protein PrgI |
| prgJ | needle_or_pilus | WP_000020431.1 | 162643–162948 | type III secretion system inner rod protein PrgJ |
| prgK | basal_body | WP_000621238.1 | 162945–163703 | type III secretion system inner membrane ring lipoprotein PrgK |

## Ablation matrix

The first row is real annotation evidence. The other rows are explicitly
synthetic perturbations of that real bundle, used only to test verifier behavior.

| Case | Flat rules | FSM | Full PDA | Stack disabled |
|---|---|---|---|---|
| Real complete bundle | FORMALLY_COMPLETE | FORMALLY_COMPLETE | FORMALLY_COMPLETE | FORMALLY_COMPLETE |
| Synthetic cross-cluster gene | FORMALLY_COMPLETE | FORMALLY_COMPLETE | VIOLATION | FORMALLY_COMPLETE |
| Synthetic missing ATPase | INCOMPLETE | INCOMPLETE | INCOMPLETE | INCOMPLETE |
| Synthetic mismatched close | FORMALLY_COMPLETE | VIOLATION | VIOLATION | VIOLATION |

The cross-cluster perturbation is the key structural ablation: flat rules and
the stack-disabled comparator still see all role names, while the full PDA
rejects the coordinate relationship. Full transition traces and finding codes
are retained in the JSON report.

## Claim boundary

This receipt validates a source-supported T3SS annotation hierarchy. It is not by itself a pathogen label, clinical diagnosis, or universal virulence assertion.
