# HelixGuard Phase 3D readiness assessment

**Assessment timestamp:** 6 November 2026, 22:12 IST  
**Current phase:** Phase 3C.2 p3 closed; documentation correction validated; Phase 3D not started  
**Overall readiness:** **BLOCKED pending owner decisions and resolution/evidence for the recorded access restriction**

## 1. Project identity and fixed objective

VERIFIED — The fixed title is **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**. The operational task remains source-defined bacterial pathogenic-capacity screening in the human context using PathogenFinder2 labels and a frozen DNABERT-S encoder. It is not clinical diagnosis, universal pathogen detection, species identification, AMR prediction or a virulence-hit label task.

VERIFIED — The established architecture remains local FASTA validation, local frozen-encoder representation, a supervised linear head and k-mer baseline, later CKKS-protected embedding transfer/remote linear-head scoring, client-side decryption/calibration, and independently sourced typed evidence with the simplest justified verifier. The Transformer is not encrypted. No classifier, CKKS or verifier implementation is claimed at this checkpoint.

## 2. Verified chronology

VERIFIED — Repository records show Phase 0 and Phase 1 complete; Phase 2B synthetic model validation complete; Phase 3A/3B metadata and synthetic FASTA audits complete; Phase 3C records 20/20 pilot acquisition; Phase 3C.1 records independent QC; Phase 3C.2 records final QC/provenance corrections; and Phase 3C.2 p3 records the malformed-DEFLATE edge-case correction.

VERIFIED — This task corrected only the opening docstrings in `docs/data/phase3c_fasta_qc_v2.py` and `docs/data/test_phase3c_fasta_qc_v2p3.py`. Current synthetic regression results are 38/38, 35/35 and 29/29, all exit code 0. Receipt: `data/reports/phase3c2_edge_case_validation_v3.json`.

UNRESOLVED — Later successful acquisition records do not establish that the earlier reported biological-safety/access restriction was resolved. The original notice, issuer, precise scope and clearance mechanism remain absent from inspected project files.

## 3. Fixed dataset, pilot and model identifiers

VERIFIED — PathogenFinder2 metadata revision: `3837caf6710da5da3038f5d1246dd82ab26e003a`. Main source metadata SHA-256: `a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645`.

VERIFIED — Proposed 1,000-record cohort: `data/manifests/bacterial_cohort_proposed.csv`, SHA-256 `192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a`. Its fixed proposal is train 600, validation 200 and sealed test 200, preserving original partitions.

VERIFIED — Pilot: `data/manifests/bacterial_pilot20_manifest.csv`, SHA-256 `83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f`, seed `20261107`, algorithm `helixguard-phase3a-pilot20-v1`. This task rechecked 20 unique versioned RefSeq accessions, 15 positive/5 negative, partitions 1/2/4 only, and 20/20 membership in the proposed training subset with matching labels and partitions. The pilot is an engineering subset, not validation evidence.

VERIFIED — Model: `zhihan1996/DNABERT-S`, revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`. Verified checkpoint SHA-256: `f3cfc3d0541859df64759e758cc4bc40fe1d5760799a7d098a9f9f09501c1e5f`; size 468,320,053 bytes. Phase 2B records 117,068,544 parameters, 12 layers, 12 heads and observed 768-dimensional frozen CUDA output.

## 4. Actual environment

VERIFIED — Git root is `D:/complete CSE/projects/capstone-final`; branch `main`; HEAD/baseline `d8b35ebe24106f244c2f3f41cf30a9f8e385886f`; origin is the private trailing-hyphen repository `https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git`. No Git mutation was performed.

VERIFIED — Python launcher check outside the sandbox returned Python 3.11.9 at `C:/Users/shiven/AppData/Local/Programs/Python/Python311/python.exe`. The existing project interpreter is `.venv/Scripts/python.exe`. `pip check` passed, and the 27 installed packages match `environment/requirements-inference.lock.txt` exactly after normalized package-name comparison.

VERIFIED — The locked inference stack includes PyTorch `2.14.1+cu132`, Transformers `4.28.1`, tokenizers `0.13.3`, NumPy `1.26.4`, einops `0.8.1` and huggingface-hub `0.25.2`. Phase 2B records RTX 5080 Laptop GPU capability 12.0 and CUDA runtime 13.2. This task did not load the model or run CUDA inference.

## 5. Tests and archive evidence

VERIFIED — Current-task synthetic software validation: v2p3 38/38, v2p2 35/35 and original v2 29/29; total 102/102, failures 0, errors 0, all exit codes 0.

VERIFIED — Historical Phase 3C/3C.1 reports record 20/20 retrieval, 20/20 gzip integrity and compressed-hash matches, 20 `PASS_PARSE`, 0 archive discrepancies and total compressed bytes 26,552,305. This task inspected those receipts but intentionally did not open, decompress, process or rehash biological archive contents.

VERIFIED — `bacterial_pilot20_provenance_review_v3.csv` currently contains 19 `NOT_VERIFIED` and one `REVIEW_REQUIRED`. File integrity/QC does not convert those provenance flags into verified biological identity.

## 6. Outstanding owner decisions

UNRESOLVED — **GCF_000176475.1 eligibility.** Local NCBI-derived metadata records suppression, failed taxonomy check and ANI mismatch. The archive, accession and source label must remain preserved. RECOMMENDATION — quarantine/exclude it from modelling without replacement or relabelling unless the owner separately approves a manifest amendment.

UNRESOLVED — **N handling.** Nine pilot records contain N bases, while the tested DNABERT-S wrapper rejects N-containing input. RECOMMENDATION — do not substitute bases. If Phase 3D is later approved, use an owner-approved deterministic eligibility rule that records every excluded window/base and resulting coverage; do not silently convert N or treat excluded content as biological evidence.

UNRESOLVED — **Window cap.** Eight versus 64 windows remains undecided. RECOMMENDATION — approve 64 evenly spaced windows as the provisional engineering cap, explicitly described as sampled coverage rather than full-genome coverage, before implementing any extractor.

UNRESOLVED — **Strand handling.** No owner decision was found in the authoritative records. RECOMMENDATION — freeze an explicit policy before implementation; the conservative initial choice is reference orientation only, with no silent reverse-complement augmentation and the limitation documented.

UNRESOLVED — **Full-cohort provenance and leakage.** Sequence-level homology and BioSample relationships are not comprehensively established, and known train/test taxonomy intersections remain. RECOMMENDATION — treat the 20-record work only as engineering feasibility and do not claim an independent or species-disjoint biological evaluation.

UNRESOLVED — **Access restriction status.** The original reported restriction and evidence of its resolution are absent. RECOMMENDATION — obtain the applicable original notice or documented clearance mechanism; do not retry, reword or route around a restricted operation.

UNRESOLVED — **Explicit Phase 3D approval.** No approval to execute biological window extraction, real embeddings or training is present in this task.

## 7. Proposed next-phase boundaries

RECOMMENDATION — If and only if all approval gates are resolved, Phase 3D should be limited to a versioned, deterministic window-eligibility/extraction policy and frozen DNABERT-S embedding feasibility on the unchanged pilot scope. It must preserve contig boundaries, accession.version, coordinates, source bytes and per-window eligibility/error receipts. It must not train a classifier, alter model weights, generate CKKS keys, expand the cohort, replace accessions or use the sealed test set.

RECOMMENDATION — Keep real feature artifacts in ignored `data/embeddings/` or another already ignored embedding-cache path. Cache identity must include sequence hash, model/tokenizer revision, parser version, window cap/stride, ambiguity policy, strand policy, pooling rule and dtype/backend.

## 8. Exact files and commands for a subsequently approved phase

VERIFIED — Required files to read before any approved Phase 3D implementation:

- `PROJECT_STATE.md`
- `data/reports/PHASE3D_READINESS_ASSESSMENT.md`
- `data/reports/phase3c2_edge_case_validation_v3.json`
- `data/manifests/bacterial_pilot20_manifest.csv`
- `data/manifests/bacterial_pilot20_provenance_review_v3.csv`
- `data/manifests/bacterial_pilot20_independent_qc_v2.csv`
- `environment/model_revision.json`
- `environment/requirements-inference.lock.txt`
- `environment/PHASE2B_MODEL_SMOKE_REPORT.md`
- `docs/data/phase3c_fasta_qc_v2.py`

VERIFIED — Safe preflight commands, which do not authorize Phase 3D execution:

```powershell
Set-Location -LiteralPath 'D:\complete CSE\projects\capstone-final'
git rev-parse --show-toplevel
git rev-parse HEAD
git branch --show-current
git remote get-url origin
git status --short --branch --untracked-files=all
Get-FileHash -Algorithm SHA256 -LiteralPath 'data\manifests\bacterial_pilot20_manifest.csv'
& '.\.venv\Scripts\python.exe' --version
& '.\.venv\Scripts\python.exe' -m pip check
& '.\.venv\Scripts\python.exe' -B 'docs\data\test_phase3c_fasta_qc_v2p3.py'
& '.\.venv\Scripts\python.exe' -B 'docs\data\test_phase3c_fasta_qc_v2p2.py'
& '.\.venv\Scripts\python.exe' -B 'docs\data\test_phase3c_fasta_qc_v2.py'
```

UNRESOLVED — No Phase 3D extractor/configuration or approved execution command exists yet. Creating and running those artifacts requires a new owner-approved Phase 3D prompt that records the six decisions above. This assessment does not invent such a command.

## 9. Stop condition

VERIFIED — **Phase 3D is blocked, not passed and not started.** Stop after this readiness assessment. No biological sequence processing, real embeddings, training, further acquisition, model modification, CKKS key generation, commit, push or remote change is authorized.
