# Publication citation check

13 November 2026. Additive check for the final manuscript; the original `V2_CITATION_AUDIT.csv` is historical and is not overwritten. Bibliography entries are ordered by first citation and checked programmatically for missing, duplicate or unused keys. Metadata checks do not imply a full-text systematic novelty review.

## Corrections and checks used in this revision

| Reference | Primary source and scope checked |
|---|---|
| PathoLM | [PMLR 261, 153-161, 2024](https://proceedings.mlr.press/v261/dip24a.html): sole author Sajib Acharjee Dip, title and published venue. Replaces stale preprint/author formatting. Prior DNA foundation-model screening is acknowledged; no universal first claim. |
| PathogenFinder2 | [DTU publication record](https://orbit.dtu.dk/en/publications/whole-genome-prediction-of-bacterial-pathogenic-capacity-on-novel/): title, first author Alfred Ferrer Florensa, Bioinformatics 42(5), btag129, DOI 10.1093/bioinformatics/btag129. Source labels/partitions are established by the local source package; HelixGuard does not reproduce this protein-language-model method. |
| DNABERT-S | [Published article](https://pmc.ncbi.nlm.nih.gov/articles/PMC12261423/): Zhihan Zhou et al., Bioinformatics 41(Suppl 1), i255-i264, 2025, DOI 10.1093/bioinformatics/btaf188. Species-aware objective; this is not prior validation of HelixGuard pathogenicity labels. |
| SpanSeq | [DTU record](https://orbit.dtu.dk/en/publications/spanseq-similarity-based-sequence-data-splitting-method-for-impro/): Alfred Ferrer Florensa et al., NAR Genomics and Bioinformatics 6(3), lqae106, 2024. Similarity-aware splitting background; HelixGuard uses its own grouping implementation. |
| Virus-Host DB | [Original article](https://doi.org/10.3390/v8030066): Mihara et al., Viruses 8(3):66, 2016. Host association is not a negative-infectivity guarantee. |
| WHO fungal priorities | [WHO source](https://www.who.int/publications/i/item/9789240060241): 2022 report, ISBN 978-92-4-006024-1. A priority list is not a complete binary pathogen/non-pathogen ground truth. |
| DeePaC-F | [Published article](https://academic.oup.com/bioinformatics/article/38/Supplement_2/ii168/6702016): Bartoszewicz, Nasri, Nowicka, Renard; 2022, 38(Suppl 2), ii168-ii174, DOI 10.1093/bioinformatics/btac495. Larger curated fungal resources exist; the project does not claim otherwise. |
| Encrypted viral classification | [IBM author/institution record](https://research.ibm.com/publications/efficient-privacy-preserving-viral-strain-classification-via-k-mer-signatures-and-fhe--1) and [author paper](https://eprint.iacr.org/2023/009.pdf): Akavia, Galili, Shaul, Weiss, Yakhini; exact title and CSF 2023. Prior encrypted genomic classification is explicitly acknowledged. |
| Calibration | [PMLR](https://proceedings.mlr.press/v70/guo17a.html): Guo, Pleiss, Sun, Weinberger; ICML 2017, pp.1321-1330. Temperature scaling background only; no borrowed accuracy claim. |
| Monte Carlo p-value convention (supplement) | [Author manuscript](https://gksmyth.github.io/pubs/PermPValuesPreprint.pdf): Phipson and Smyth, Statistical Applications in Genetics and Molecular Biology 9(1), Article 39, 2010, DOI 10.2202/1544-6115.1585. Supports the plus-one convention; it does not validate global exchangeability for the pilot. |

Other retained metadata (WSPC, BacSPaD, DeePaC, LoRA preprint, CKKS, TenSEAL, sourmash and the two annotation-background references) are documented in the existing audits and retained with bounded background claims. LoRA and TenSEAL are labelled arXiv references rather than assigned an unchecked conference venue. BacSPaD is only a possible future cohort; no claim of its use or independent validation is made.

## Claim discipline

The paper's contribution is the implemented integration, measured encrypted-head boundary, separate annotation verifier and auditable study. It does not assert a globally first universal detector, new cryptography, classifier accuracy improvement from verification, or superiority by comparing unrelated published metrics. Annotation references establish background context, not uploaded-sequence identity, function or causality. Broader novelty confirmation and venue-specific citation style remain part of submission review.
