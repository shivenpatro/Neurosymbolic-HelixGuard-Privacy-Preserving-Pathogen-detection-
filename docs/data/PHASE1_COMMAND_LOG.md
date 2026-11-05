# Phase 1 exact command and action log

VERIFIED — 6 November 2026, Asia/Calcutta. Working directory for shell commands: `D:\complete CSE\projects\capstone-final`. No credentials are included. Python here-strings were transient command input unless the saved offline helper path is named. Only the Git remote checks and pinned public metadata read needed network access; no shell install, clone, commit, push or model/genome operation was executed.

## Initial reads and preflight

VERIFIED — Each of the following separate shell reads returned exit 0:

```powershell
Get-Content -LiteralPath 'C:\Users\shiven\.codex\attachments\987ef96a-aa8d-4879-9d38-31e0d81034df\Pasted text.txt' -Raw
Get-Content -LiteralPath 'PHASE0_REPOSITORY_AUDIT.md' -Raw
Get-Content -LiteralPath 'PHASE0_BACTERIA_DATA_AUDIT.md' -Raw
Get-Content -LiteralPath 'PHASE0_MODEL_AND_CKKS_FEASIBILITY.md' -Raw
Get-Content -LiteralPath 'PHASE0_SOLO_CRITICAL_PATH.md' -Raw
Get-Content -LiteralPath 'PROJECT_STATE.md' -Raw
```

VERIFIED — Combined output rendering was truncated; complete already-read bacterial/model texts were displayed from tool memory separately. No files were reread or changed by those display calls.

VERIFIED — Exact mixed preflight shell command (composite exit 1; inner `git remote -v` exit 128 because `.git` did not yet exist; final `rg` exit 1 means no matching AGENTS.md):

```powershell
Get-Content -LiteralPath 'D:\UserFolders\Downloads\HELIXGUARD_MASTER_SPEC.md' | Select-Object -First 142; Get-Location; Test-Path -LiteralPath '.git'; git remote -v; Write-Output "git_remote_exit=$LASTEXITCODE"; Get-ChildItem -LiteralPath . -Force -Recurse | Select-Object FullName,Length | Format-Table -AutoSize; Get-FileHash -Algorithm SHA256 -Path .\*.md | Format-List; rg --files --hidden -g '*AGENTS.md' -g '!.git/**'
```

VERIFIED — Initial remote checks ran in a standard-library subprocess wrapper with a 50-second timeout and command-local `GIT_TERMINAL_PROMPT=0`, `GCM_INTERACTIVE=Never` to avoid interactive authentication. Both returned exit 0 with stdout `""` and stderr `""`; wrapper exit 0:

```powershell
git ls-remote --symref https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git HEAD
git ls-remote https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git
```

## Guarded Git initialization

VERIFIED — Exact shell command:

```powershell
@'
from pathlib import Path
import subprocess,hashlib,json
root=Path.cwd(); expected_root=Path(r'D:\complete CSE\projects\capstone-final')
expected={'PHASE0_BACTERIA_DATA_AUDIT.md':'969253c0f23598a51ce1d05aad098f5be1ac0ea120654fa12bc509dbd7ce0905','PHASE0_MODEL_AND_CKKS_FEASIBILITY.md':'c02be8eba6fcecc6a83dbc4ba552bd06680d691af7fd4cd8a23451e3cd9df0e6','PHASE0_REPOSITORY_AUDIT.md':'f72d534aceb8dbf7878165fceb6f7cc0611afa8c1eb2d6b6b2be685aff80827c','PHASE0_SOLO_CRITICAL_PATH.md':'2a3afbb9d0ad0d03c229280259ff3a1921b5ba51d3858ffa9f652f0181acff3d','PROJECT_STATE.md':'5603cbc3b01fcd36b828d2829d6780d25de5607eb21f12fe82a59d8a75db58af'}
assert root.resolve()==expected_root.resolve()
assert not (root/'.git').exists()
assert {p.name for p in root.iterdir()}==set(expected)
assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==h for n,h in expected.items())
print('PRE_MUTATION_CHECKS_PASS',flush=True)
commands=[['git','init','-b','main'],['git','remote','add','origin','https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git'],['git','rev-parse','--show-toplevel'],['git','branch','--show-current'],['git','remote','-v'],['git','status','--short','--branch']]
for args in commands:
 r=subprocess.run(args,capture_output=True,text=True); print(json.dumps({'command':subprocess.list2cmdline(args),'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr}),flush=True)
 if r.returncode: raise SystemExit(r.returncode)
assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==h for n,h in expected.items())
print('BASELINE_BYTES_PRESERVED',flush=True)
'@ | python -u -B -
```

VERIFIED — Exit 0. Output:

```text
PRE_MUTATION_CHECKS_PASS
{"command": "git init -b main", "exit_code": 0, "stdout": "Initialized empty Git repository in D:/complete CSE/projects/capstone-final/.git/\n", "stderr": ""}
{"command": "git remote add origin https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git", "exit_code": 0, "stdout": "", "stderr": ""}
{"command": "git rev-parse --show-toplevel", "exit_code": 0, "stdout": "D:/complete CSE/projects/capstone-final\n", "stderr": ""}
{"command": "git branch --show-current", "exit_code": 0, "stdout": "main\n", "stderr": ""}
{"command": "git remote -v", "exit_code": 0, "stdout": "origin\thttps://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git (fetch)\norigin\thttps://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git (push)\n", "stderr": ""}
{"command": "git status --short --branch", "exit_code": 0, "stdout": "## No commits yet on main\n?? PHASE0_BACTERIA_DATA_AUDIT.md\n?? PHASE0_MODEL_AND_CKKS_FEASIBILITY.md\n?? PHASE0_REPOSITORY_AUDIT.md\n?? PHASE0_SOLO_CRITICAL_PATH.md\n?? PROJECT_STATE.md\n", "stderr": ""}
BASELINE_BYTES_PRESERVED

```

## Pinned metadata acquisition

VERIFIED — Exact shell command:

```powershell
@'
from pathlib import Path
import urllib.request,hashlib,json,datetime,stat,subprocess
root=Path.cwd(); assert root.resolve()==Path(r'D:\complete CSE\projects\capstone-final').resolve()
remote=subprocess.check_output(['git','remote','get-url','origin'],text=True).strip(); assert remote=='https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git'
rev='3837caf6710da5da3038f5d1246dd82ab26e003a'; base='https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/'+rev+'/'
items=[('METADATA_PF2DB.tsv','data/PathogenFinder2_dataset/METADATA_PF2DB.tsv','a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645'),('METADATA_2024strain.tsv','data/PathogenFinder2_dataset/METADATA_2024strain.tsv','7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc'),('DataPF2.md','docs/DataPF2.md',None),('LICENSE.PathogenFinder2.txt','LICENSE',None)]
fetched=[]
for name,path,expected in items:
 request=urllib.request.Request(base+path,headers={'User-Agent':'HelixGuard-Phase1-metadata-audit'})
 with urllib.request.urlopen(request,timeout=30) as response: payload=response.read(); resolved_url=response.url
 digest=hashlib.sha256(payload).hexdigest()
 if expected and digest!=expected: raise SystemExit('STOP: checksum mismatch for '+name+' actual='+digest)
 payload.decode('utf-8-sig')
 fetched.append((name,payload,{'name':name,'url':base+path,'resolved_url':resolved_url,'revision':rev,'bytes':len(payload),'sha256':digest,'expected_sha256':expected,'retrieved_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}))
 print(json.dumps(fetched[-1][2]),flush=True)
source=root/'data'/'source_metadata'; docs=root/'docs'/'data'; manifests=root/'data'/'manifests'
assert all(not (source/name).exists() for name,_,_ in fetched)
assert not (docs/'phase1_source_receipt.json').exists()
for folder in [source,docs,manifests]: folder.mkdir(parents=True,exist_ok=True)
for name,payload,receipt in fetched:
 with (source/name).open('xb') as out: out.write(payload)
 (source/name).chmod(stat.S_IREAD)
with (docs/'phase1_source_receipt.json').open('x',encoding='utf-8',newline='\n') as out: json.dump({'source_repository':'https://github.com/genomicepidemiology/PathogenFinder2','revision':rev,'files':[r for _,_,r in fetched]},out,indent=2); out.write('\n')
print('SAVED_FOUR_SOURCE_TEXT_FILES_AFTER_ALL_HASH_CHECKS',flush=True)
'@ | python -u -B -
```

VERIFIED — The launch yielded a running session; completion returned exit 0. Initial output and completion output follow.

```text
{"name": "METADATA_PF2DB.tsv", "url": "https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/data/PathogenFinder2_dataset/METADATA_PF2DB.tsv", "resolved_url": "https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/data/PathogenFinder2_dataset/METADATA_PF2DB.tsv", "revision": "3837caf6710da5da3038f5d1246dd82ab26e003a", "bytes": 7940211, "sha256": "a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645", "expected_sha256": "a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645", "retrieved_at_utc": "2026-11-05T21:27:46.734939+00:00"}
{"name": "METADATA_2024strain.tsv", "url": "https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/data/PathogenFinder2_dataset/METADATA_2024strain.tsv", "resolved_url": "https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/data/PathogenFinder2_dataset/METADATA_2024strain.tsv", "revision": "3837caf6710da5da3038f5d1246dd82ab26e003a", "bytes": 1334964, "sha256": "7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc", "expected_sha256": "7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc", "retrieved_at_utc": "2026-11-05T21:27:48.037105+00:00"}
{"name": "DataPF2.md", "url": "https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/docs/DataPF2.md", "resolved_url": "https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/docs/DataPF2.md", "revision": "3837caf6710da5da3038f5d1246dd82ab26e003a", "bytes": 2851, "sha256": "638919f49b0cb237e21c3e9898beae8e315e2a779a5c7893913c944b8ab15f7e", "expected_sha256": null, "retrieved_at_utc": "2026-11-05T21:27:48.583868+00:00"}
{"name": "LICENSE.PathogenFinder2.txt", "url": "https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/LICENSE", "resolved_url": "https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/LICENSE", "revision": "3837caf6710da5da3038f5d1246dd82ab26e003a", "bytes": 11357, "sha256": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4", "expected_sha256": null, "retrieved_at_utc": "2026-11-05T21:27:48.994304+00:00"}
SAVED_FOUR_SOURCE_TEXT_FILES_AFTER_ALL_HASH_CHECKS

```

## First offline metadata audit

VERIFIED — Exact shell command:

```powershell
python -B docs/data/phase1_data_contract.py audit
```

VERIFIED — Exit 0. Output:

```text
{
  "algorithm": "helixguard-phase1-v1",
  "artifact_sha256": {
    "data/manifests/bacterial_cohort_proposed.csv": "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a",
    "data/manifests/bacterial_main_later_overlaps.csv": "a60d712ce040f229ddaf710e751cf6da65897eb49a791425560f8f6f13c1709d",
    "data/manifests/bacterial_selection_audit.csv": "28480bbebbb7952285cfe37c3632125245cf4eafd990e1e5ce5e6a6fb197843c",
    "docs/data/phase1_selection_summary.json": "d0278878dd24200fe60362b93c3d7aff51395c940dfa5c4e1bee351354bff97f"
  },
  "biosample_available_in_source": false,
  "cohort_organism_name_intersections": {
    "train__test": 2,
    "train__validation": 3,
    "validation__test": 0
  },
  "cohort_taxonomy_id_intersections": {
    "train__test": 2,
    "train__validation": 3,
    "validation__test": 0
  },
  "deterministic_reversed_input_check": "PASS",
  "eligible_component_representatives": 21043,
  "exclusion_reasons": {
    "metadata_component_crosses_official_partitions": 4,
    "metadata_component_has_conflicting_source_labels": 4,
    "metadata_component_nonrepresentative": 128,
    "not_selected_by_seeded_rank": 20043
  },
  "live_genome_resolution": "NOT_CHECKED",
  "main_later_overlap_partition_counts": {
    "1": 4,
    "2": 6,
    "4": 2,
    "5": 2
  },
  "main_later_overlap_records": 14,
  "metadata_components": 21047,
  "quotas": {
    "1": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "2": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "3": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "4": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "5": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    }
  },
  "seed": "20261106",
  "selected_assembly_levels": {
    "Chromosome": 10,
    "Complete Genome": 96,
    "Contig": 527,
    "Scaffold": 367
  },
  "selected_later_overlap_records": 0,
  "selected_missing_both_strain_fields": 3,
  "selected_origin_db_strings": {
    "ENA": 152,
    "ENA, ENA": 1,
    "ENA, ENA, ENA, ENA, NCBI": 1,
    "ENA, ENA, ENA, NCBI, Patric (diseases)": 1,
    "ENA, ENA, NCBI": 6,
    "ENA, ENA, NCBI, Patric (diseases)": 3,
    "ENA, NCBI": 184,
    "ENA, NCBI, Patric (diseases)": 135,
    "ENA, NCBI, Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "ENA, NCBI, Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "ENA, Patric (diseases)": 102,
    "ENA, Patric (diseases), Patric (diseases)": 3,
    "ENA, Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "Extremophile": 16,
    "Microbiome (HMP1)": 37,
    "NCBI": 45,
    "NCBI, Patric (diseases)": 32,
    "NCBI, Patric (diseases), Patric (diseases), Patric (diseases)": 2,
    "Patric (diseases)": 96,
    "Patric (diseases), Patric (diseases)": 3,
    "Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "Patric (microbiome)": 32,
    "Patric (microbiome), Microbiome (HMP1)": 21,
    "Patric (nonpathogen)": 21,
    "Patric (nonpathogen), Patric (microbiome)": 38,
    "Patric (nonpathogen), Patric (probiotic)": 2,
    "Patric (probiotic)": 60,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1
  },
  "selected_rows": 1000,
  "selected_split_counts": {
    "test": 200,
    "train": 600,
    "validation": 200
  },
  "selected_split_labels": {
    "test": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "train": {
      "No Pathogenic": 138,
      "Pathogenic": 462
    },
    "validation": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    }
  },
  "selected_unique_organism_name_strings": 494,
  "selected_unique_taxonomy_ids": 494,
  "sequence_duplicate_and_homology_checks": "NOT_CHECKED_NO_SEQUENCE",
  "source_hashes": {
    "METADATA_2024strain.tsv": "7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc",
    "METADATA_PF2DB.tsv": "a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645"
  },
  "source_later_labels": {
    "No Pathogenic": 174,
    "Pathogenic": 3703
  },
  "source_later_rows": 3877,
  "source_main_labels": {
    "No Pathogenic": 4882,
    "Pathogenic": 16297
  },
  "source_main_rows": 21179,
  "source_partition_labels": {
    "1": {
      "No Pathogenic": 977,
      "Pathogenic": 3256
    },
    "2": {
      "No Pathogenic": 977,
      "Pathogenic": 3261
    },
    "3": {
      "No Pathogenic": 976,
      "Pathogenic": 3261
    },
    "4": {
      "No Pathogenic": 976,
      "Pathogenic": 3260
    },
    "5": {
      "No Pathogenic": 976,
      "Pathogenic": 3259
    }
  },
  "source_revision": "3837caf6710da5da3038f5d1246dd82ab26e003a",
  "test_status": "SEALED_FOR_MODEL_TUNING_NOT_ACCESS_CONTROLLED",
  "unknown_source_label_rows": 0,
  "validation_mode": "audit",
  "window_count_decision": "UNRESOLVED_8_VERSUS_64_NOT_IMPLEMENTED"
}

```

## First derived draft generation

VERIFIED — Exact shell command:

```powershell
python -B docs/data/phase1_data_contract.py build
```

VERIFIED — Exit 0. Output:

```text
{
  "algorithm": "helixguard-phase1-v1",
  "artifact_sha256": {
    "data/manifests/bacterial_cohort_proposed.csv": "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a",
    "data/manifests/bacterial_main_later_overlaps.csv": "a60d712ce040f229ddaf710e751cf6da65897eb49a791425560f8f6f13c1709d",
    "data/manifests/bacterial_metadata_group_review.csv": "7fdb94c599b0f8d62e5fe86f2903d7e717f54d16f110e9fd0fd22e6ef419ea52",
    "data/manifests/bacterial_selection_audit.csv": "28480bbebbb7952285cfe37c3632125245cf4eafd990e1e5ce5e6a6fb197843c",
    "docs/data/phase1_selection_summary.json": "d0278878dd24200fe60362b93c3d7aff51395c940dfa5c4e1bee351354bff97f"
  },
  "biosample_available_in_source": false,
  "cohort_organism_name_intersections": {
    "train__test": 2,
    "train__validation": 3,
    "validation__test": 0
  },
  "cohort_taxonomy_id_intersections": {
    "train__test": 2,
    "train__validation": 3,
    "validation__test": 0
  },
  "deterministic_reversed_input_check": "PASS",
  "eligible_component_representatives": 21043,
  "exclusion_reasons": {
    "metadata_component_crosses_official_partitions": 4,
    "metadata_component_has_conflicting_source_labels": 4,
    "metadata_component_nonrepresentative": 128,
    "not_selected_by_seeded_rank": 20043
  },
  "live_genome_resolution": "NOT_CHECKED",
  "main_later_overlap_partition_counts": {
    "1": 4,
    "2": 6,
    "4": 2,
    "5": 2
  },
  "main_later_overlap_records": 14,
  "metadata_components": 21047,
  "quotas": {
    "1": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "2": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "3": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "4": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "5": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    }
  },
  "seed": "20261106",
  "selected_assembly_levels": {
    "Chromosome": 10,
    "Complete Genome": 96,
    "Contig": 527,
    "Scaffold": 367
  },
  "selected_later_overlap_records": 0,
  "selected_missing_both_strain_fields": 3,
  "selected_origin_db_strings": {
    "ENA": 152,
    "ENA, ENA": 1,
    "ENA, ENA, ENA, ENA, NCBI": 1,
    "ENA, ENA, ENA, NCBI, Patric (diseases)": 1,
    "ENA, ENA, NCBI": 6,
    "ENA, ENA, NCBI, Patric (diseases)": 3,
    "ENA, NCBI": 184,
    "ENA, NCBI, Patric (diseases)": 135,
    "ENA, NCBI, Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "ENA, NCBI, Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "ENA, Patric (diseases)": 102,
    "ENA, Patric (diseases), Patric (diseases)": 3,
    "ENA, Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "Extremophile": 16,
    "Microbiome (HMP1)": 37,
    "NCBI": 45,
    "NCBI, Patric (diseases)": 32,
    "NCBI, Patric (diseases), Patric (diseases), Patric (diseases)": 2,
    "Patric (diseases)": 96,
    "Patric (diseases), Patric (diseases)": 3,
    "Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "Patric (microbiome)": 32,
    "Patric (microbiome), Microbiome (HMP1)": 21,
    "Patric (nonpathogen)": 21,
    "Patric (nonpathogen), Patric (microbiome)": 38,
    "Patric (nonpathogen), Patric (probiotic)": 2,
    "Patric (probiotic)": 60,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1
  },
  "selected_rows": 1000,
  "selected_split_counts": {
    "test": 200,
    "train": 600,
    "validation": 200
  },
  "selected_split_labels": {
    "test": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "train": {
      "No Pathogenic": 138,
      "Pathogenic": 462
    },
    "validation": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    }
  },
  "selected_unique_organism_name_strings": 494,
  "selected_unique_taxonomy_ids": 494,
  "sequence_duplicate_and_homology_checks": "NOT_CHECKED_NO_SEQUENCE",
  "source_hashes": {
    "METADATA_2024strain.tsv": "7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc",
    "METADATA_PF2DB.tsv": "a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645"
  },
  "source_later_labels": {
    "No Pathogenic": 174,
    "Pathogenic": 3703
  },
  "source_later_rows": 3877,
  "source_main_labels": {
    "No Pathogenic": 4882,
    "Pathogenic": 16297
  },
  "source_main_rows": 21179,
  "source_partition_labels": {
    "1": {
      "No Pathogenic": 977,
      "Pathogenic": 3256
    },
    "2": {
      "No Pathogenic": 977,
      "Pathogenic": 3261
    },
    "3": {
      "No Pathogenic": 976,
      "Pathogenic": 3261
    },
    "4": {
      "No Pathogenic": 976,
      "Pathogenic": 3260
    },
    "5": {
      "No Pathogenic": 976,
      "Pathogenic": 3259
    }
  },
  "source_revision": "3837caf6710da5da3038f5d1246dd82ab26e003a",
  "test_status": "SEALED_FOR_MODEL_TUNING_NOT_ACCESS_CONTROLLED",
  "unknown_source_label_rows": 0,
  "validation_mode": "build",
  "window_count_decision": "UNRESOLVED_8_VERSUS_64_NOT_IMPLEMENTED"
}

```

## Source/group review and Phase 0 state snapshot

VERIFIED — Exact shell command:

```powershell
@'
from pathlib import Path
import csv,io,json,hashlib
root=Path.cwd()
print((root/'data/source_metadata/DataPF2.md').read_text(encoding='utf-8'))
cohort=list(csv.DictReader((root/'data/manifests/bacterial_cohort_proposed.csv').open(encoding='utf-8',newline='')))
review=list(csv.DictReader((root/'data/manifests/bacterial_metadata_group_review.csv').open(encoding='utf-8',newline='')))
print('METADATA_GROUP_REVIEW',json.dumps([{k:r[k] for k in ['refseq_accession_version','organism','strain','source_phenotype','original_partition','metadata_component_id','exclusion_uncertainty_reason']} for r in review],indent=2))
for field in ['taxonomy_id','organism']:
 for a,b in [('train','validation'),('train','test'),('validation','test')]:
  common={r[field] for r in cohort if r['proposed_split']==a}&{r[field] for r in cohort if r['proposed_split']==b}
  print('SELECTED_SHARED',field,a,b,sorted(common))
expected={'PHASE0_BACTERIA_DATA_AUDIT.md':'969253c0f23598a51ce1d05aad098f5be1ac0ea120654fa12bc509dbd7ce0905','PHASE0_MODEL_AND_CKKS_FEASIBILITY.md':'c02be8eba6fcecc6a83dbc4ba552bd06680d691af7fd4cd8a23451e3cd9df0e6','PHASE0_REPOSITORY_AUDIT.md':'f72d534aceb8dbf7878165fceb6f7cc0611afa8c1eb2d6b6b2be685aff80827c','PHASE0_SOLO_CRITICAL_PATH.md':'2a3afbb9d0ad0d03c229280259ff3a1921b5ba51d3858ffa9f652f0181acff3d','PROJECT_STATE.md':'5603cbc3b01fcd36b828d2829d6780d25de5607eb21f12fe82a59d8a75db58af'}
assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==h for n,h in expected.items())
print('ALL_FIVE_PHASE0_HASHES_STILL_MATCH')
backup=root/'docs/data/PROJECT_STATE_PHASE0_BASELINE.md'
with backup.open('xb') as out: out.write((root/'PROJECT_STATE.md').read_bytes())
with (root/'docs/data/phase0_baseline_hashes.json').open('x',encoding='utf-8',newline='\n') as out:
 json.dump({'baseline_sha256':expected,'original_state_bytes':len((root/'PROJECT_STATE.md').read_bytes()),'state_preservation_path':'docs/data/PROJECT_STATE_PHASE0_BASELINE.md'},out,indent=2); out.write('\n')
print('PRESERVED_PHASE0_STATE_SNAPSHOT')
'@ | python -B -
```

VERIFIED — Exit 0. Output:

```text
# PathogenFinder2 Data

The data used for training and testing PathogenFinder2 is contained in this repository in [link](../data/).
This folder contains *configs* (templates for running PathogenFinder2) and *PathogenFinder2_dataset* (metadata used for trianing and testing PathogenFinder2)

## Configs
This folder contains the files "config_empty.json" and "config_train.json", that can be used as templates for running PathogenFinder2 with the --config option.

## PathogenFinder2_dataset
This folder contains the metadata used for building the dataset of PathogenFinder2, which was used for training the model and evaluating it. We provide with a tsv file where each entry is one of the bacterial genomes used for training/testing, and each column provides information about the genome, including the accession number to download the sequence. 

The metadata files were created as described in the article. Furthermore, each sample (row) contains information from the phenotypic database (NCBI, ENA, Patric...) and RefSeq database.
### METADATA_PF2DB
*Created: November 2023*

TSV [file](../data/PathogenFinder2_dataset/METADATA_PF2DB.tsv) with the entries used for training and testing the model. 

**Columns**:

* **Species_DBs**: Name of the bacterial species on the phenotypic database
* **Strain_DBs**: Name of the bacterial strain on the phenotypic database
* **Origin DB**: Name of the phenotypic database(s) the entry was found.
* **Taxonomy ID**: Taxonomy ID on the phenotypic database
* **Species abb.**: Species abbreviation with the phenotypic database.
* **Assembly Accession Genbank**: Accession in GenBank
* **FTP path genbank**: FTP link to the Genbank entry
* **Assembly Accession RefSeq**: Accession in RefSeq
* **FTP path refseq**: FTP link to the RefSeq entry
* **TaxID refseq**: Taxonomy ID in RefSeq
* **Organism Name Refseq**: Organism name (Species) in RefSeq
* **Infraspecific Name Refseq**: Strain name in RefSeq
* **version_status_refseq**: Version status of RefSeq entry
* **assembly_level_refseq**: Assembly level on RefSeq
* **seq_rel_date_refseq**: Release date of RefSeq
* **Partition**: Partition number for PathogenFinder2. 1-4 were used for training, 5 for testing. The partitions were produced with SpanSeq.
* **Protein Count**: Amount of proteins predicted with Prodigal. Numer necessary for training with Bucketing.
* **PathoPhenotype**: Annotated pathogenic phenotype.

### METADATA_2024strain
*Created: December 2024*

TSV [file](../data/PathogenFinder2_dataset/METADATA_2024strain.tsv) with the entries used for testing the model. It has the same format as "METADATA_PF2DB.tsv" Columns **Partition** and **Protein Count** are not included, as the first was only necessary to separate the test and training set (this dataset was only used for testing); while **Protein Count** was only necessary for training.
METADATA_GROUP_REVIEW [
  {
    "refseq_accession_version": "GCF_002128345.1",
    "organism": "Oxalobacter formigenes OXCC13",
    "strain": "strain=OXCC13",
    "source_phenotype": "Pathogenic",
    "original_partition": "2",
    "metadata_component_id": "meta_d538a57907ec257e56500a91",
    "exclusion_uncertainty_reason": "metadata_component_has_conflicting_source_labels"
  },
  {
    "refseq_accession_version": "GCF_003854935.1",
    "organism": "Cupriavidus pauculus",
    "strain": "strain=FDAARGOS_614",
    "source_phenotype": "Pathogenic",
    "original_partition": "4",
    "metadata_component_id": "meta_0bdae979d553aa5ef19c3b98",
    "exclusion_uncertainty_reason": "metadata_component_crosses_official_partitions"
  },
  {
    "refseq_accession_version": "GCF_008693385.1",
    "organism": "Cupriavidus pauculus",
    "strain": "strain=FDAARGOS_664",
    "source_phenotype": "Pathogenic",
    "original_partition": "5",
    "metadata_component_id": "meta_0bdae979d553aa5ef19c3b98",
    "exclusion_uncertainty_reason": "metadata_component_crosses_official_partitions"
  },
  {
    "refseq_accession_version": "GCF_009496205.1",
    "organism": "Streptococcus mitis",
    "strain": "strain=SM11",
    "source_phenotype": "Pathogenic",
    "original_partition": "5",
    "metadata_component_id": "meta_b759ae5fbc3e36ddd2851d7e",
    "exclusion_uncertainty_reason": "metadata_component_crosses_official_partitions"
  },
  {
    "refseq_accession_version": "GCF_018127865.1",
    "organism": "Prevotella nigrescens F0103",
    "strain": "strain=F0103",
    "source_phenotype": "Pathogenic",
    "original_partition": "4",
    "metadata_component_id": "meta_cfb8a272d2243f549197984f",
    "exclusion_uncertainty_reason": "metadata_component_has_conflicting_source_labels"
  },
  {
    "refseq_accession_version": "GCF_021893145.1",
    "organism": "Streptococcus mitis",
    "strain": "strain=SM11",
    "source_phenotype": "Pathogenic",
    "original_partition": "1",
    "metadata_component_id": "meta_b759ae5fbc3e36ddd2851d7e",
    "exclusion_uncertainty_reason": "metadata_component_crosses_official_partitions"
  },
  {
    "refseq_accession_version": "GCF_000158495.1",
    "organism": "Oxalobacter formigenes OXCC13",
    "strain": "strain=OXCC13",
    "source_phenotype": "No Pathogenic",
    "original_partition": "2",
    "metadata_component_id": "meta_d538a57907ec257e56500a91",
    "exclusion_uncertainty_reason": "metadata_component_has_conflicting_source_labels"
  },
  {
    "refseq_accession_version": "GCF_000336235.1",
    "organism": "Prevotella nigrescens F0103",
    "strain": "strain=F0103",
    "source_phenotype": "No Pathogenic",
    "original_partition": "4",
    "metadata_component_id": "meta_cfb8a272d2243f549197984f",
    "exclusion_uncertainty_reason": "metadata_component_has_conflicting_source_labels"
  }
]
SELECTED_SHARED taxonomy_id train validation ['33038', '40324', '61645']
SELECTED_SHARED taxonomy_id train test ['195', '550']
SELECTED_SHARED taxonomy_id validation test []
SELECTED_SHARED organism train validation ['Enterobacter asburiae', 'Stenotrophomonas maltophilia', '[Ruminococcus] gnavus']
SELECTED_SHARED organism train test ['Campylobacter coli', 'Enterobacter cloacae']
SELECTED_SHARED organism validation test []
ALL_FIVE_PHASE0_HASHES_STILL_MATCH
PRESERVED_PHASE0_STATE_SNAPSHOT

```

## First deterministic check

VERIFIED — Exact shell command:

```powershell
python -B docs/data/phase1_data_contract.py check
```

VERIFIED — Exit 0. Output:

```text
{
  "algorithm": "helixguard-phase1-v1",
  "artifact_sha256": {
    "data/manifests/bacterial_cohort_proposed.csv": "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a",
    "data/manifests/bacterial_main_later_overlaps.csv": "a60d712ce040f229ddaf710e751cf6da65897eb49a791425560f8f6f13c1709d",
    "data/manifests/bacterial_metadata_group_review.csv": "7fdb94c599b0f8d62e5fe86f2903d7e717f54d16f110e9fd0fd22e6ef419ea52",
    "data/manifests/bacterial_selection_audit.csv": "28480bbebbb7952285cfe37c3632125245cf4eafd990e1e5ce5e6a6fb197843c",
    "docs/data/phase1_selection_summary.json": "d0278878dd24200fe60362b93c3d7aff51395c940dfa5c4e1bee351354bff97f"
  },
  "biosample_available_in_source": false,
  "cohort_organism_name_intersections": {
    "train__test": 2,
    "train__validation": 3,
    "validation__test": 0
  },
  "cohort_taxonomy_id_intersections": {
    "train__test": 2,
    "train__validation": 3,
    "validation__test": 0
  },
  "deterministic_reversed_input_check": "PASS",
  "eligible_component_representatives": 21043,
  "exclusion_reasons": {
    "metadata_component_crosses_official_partitions": 4,
    "metadata_component_has_conflicting_source_labels": 4,
    "metadata_component_nonrepresentative": 128,
    "not_selected_by_seeded_rank": 20043
  },
  "live_genome_resolution": "NOT_CHECKED",
  "main_later_overlap_partition_counts": {
    "1": 4,
    "2": 6,
    "4": 2,
    "5": 2
  },
  "main_later_overlap_records": 14,
  "metadata_components": 21047,
  "quotas": {
    "1": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "2": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "3": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "4": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "5": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    }
  },
  "seed": "20261106",
  "selected_assembly_levels": {
    "Chromosome": 10,
    "Complete Genome": 96,
    "Contig": 527,
    "Scaffold": 367
  },
  "selected_later_overlap_records": 0,
  "selected_missing_both_strain_fields": 3,
  "selected_origin_db_strings": {
    "ENA": 152,
    "ENA, ENA": 1,
    "ENA, ENA, ENA, ENA, NCBI": 1,
    "ENA, ENA, ENA, NCBI, Patric (diseases)": 1,
    "ENA, ENA, NCBI": 6,
    "ENA, ENA, NCBI, Patric (diseases)": 3,
    "ENA, NCBI": 184,
    "ENA, NCBI, Patric (diseases)": 135,
    "ENA, NCBI, Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "ENA, NCBI, Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "ENA, Patric (diseases)": 102,
    "ENA, Patric (diseases), Patric (diseases)": 3,
    "ENA, Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "Extremophile": 16,
    "Microbiome (HMP1)": 37,
    "NCBI": 45,
    "NCBI, Patric (diseases)": 32,
    "NCBI, Patric (diseases), Patric (diseases), Patric (diseases)": 2,
    "Patric (diseases)": 96,
    "Patric (diseases), Patric (diseases)": 3,
    "Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "Patric (microbiome)": 32,
    "Patric (microbiome), Microbiome (HMP1)": 21,
    "Patric (nonpathogen)": 21,
    "Patric (nonpathogen), Patric (microbiome)": 38,
    "Patric (nonpathogen), Patric (probiotic)": 2,
    "Patric (probiotic)": 60,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1
  },
  "selected_rows": 1000,
  "selected_split_counts": {
    "test": 200,
    "train": 600,
    "validation": 200
  },
  "selected_split_labels": {
    "test": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "train": {
      "No Pathogenic": 138,
      "Pathogenic": 462
    },
    "validation": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    }
  },
  "selected_unique_organism_name_strings": 494,
  "selected_unique_taxonomy_ids": 494,
  "sequence_duplicate_and_homology_checks": "NOT_CHECKED_NO_SEQUENCE",
  "source_hashes": {
    "METADATA_2024strain.tsv": "7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc",
    "METADATA_PF2DB.tsv": "a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645"
  },
  "source_later_labels": {
    "No Pathogenic": 174,
    "Pathogenic": 3703
  },
  "source_later_rows": 3877,
  "source_main_labels": {
    "No Pathogenic": 4882,
    "Pathogenic": 16297
  },
  "source_main_rows": 21179,
  "source_partition_labels": {
    "1": {
      "No Pathogenic": 977,
      "Pathogenic": 3256
    },
    "2": {
      "No Pathogenic": 977,
      "Pathogenic": 3261
    },
    "3": {
      "No Pathogenic": 976,
      "Pathogenic": 3261
    },
    "4": {
      "No Pathogenic": 976,
      "Pathogenic": 3260
    },
    "5": {
      "No Pathogenic": 976,
      "Pathogenic": 3259
    }
  },
  "source_revision": "3837caf6710da5da3038f5d1246dd82ab26e003a",
  "test_status": "SEALED_FOR_MODEL_TUNING_NOT_ACCESS_CONTROLLED",
  "unknown_source_label_rows": 0,
  "validation_mode": "check",
  "window_count_decision": "UNRESOLVED_8_VERSUS_64_NOT_IMPLEMENTED"
}

```

## Inspecting exact strain aliases

VERIFIED — Exact shell command:

```powershell
@'
import csv,json
from pathlib import Path
rows=list(csv.DictReader(Path('data/manifests/bacterial_metadata_group_review.csv').open(encoding='utf-8',newline='')))
print(json.dumps([{k:r[k] for k in ['refseq_accession_version','strain_source_dbs','strain_refseq','taxonomy_id','original_partition','source_phenotype']} for r in rows],indent=2))
'@ | python -B -
```

VERIFIED — Exit 0. Output:

```text
[
  {
    "refseq_accession_version": "GCF_002128345.1",
    "strain_source_dbs": "OXCC13",
    "strain_refseq": "strain=OXCC13",
    "taxonomy_id": "556269",
    "original_partition": "2",
    "source_phenotype": "Pathogenic"
  },
  {
    "refseq_accession_version": "GCF_003854935.1",
    "strain_source_dbs": "Not applicable",
    "strain_refseq": "strain=FDAARGOS_614",
    "taxonomy_id": "82633",
    "original_partition": "4",
    "source_phenotype": "Pathogenic"
  },
  {
    "refseq_accession_version": "GCF_008693385.1",
    "strain_source_dbs": "Not applicable",
    "strain_refseq": "strain=FDAARGOS_664",
    "taxonomy_id": "82633",
    "original_partition": "5",
    "source_phenotype": "Pathogenic"
  },
  {
    "refseq_accession_version": "GCF_009496205.1",
    "strain_source_dbs": "SM11",
    "strain_refseq": "strain=SM11",
    "taxonomy_id": "28037",
    "original_partition": "5",
    "source_phenotype": "Pathogenic"
  },
  {
    "refseq_accession_version": "GCF_018127865.1",
    "strain_source_dbs": "F0103",
    "strain_refseq": "strain=F0103",
    "taxonomy_id": "702439",
    "original_partition": "4",
    "source_phenotype": "Pathogenic"
  },
  {
    "refseq_accession_version": "GCF_021893145.1",
    "strain_source_dbs": "SM11",
    "strain_refseq": "strain=SM11",
    "taxonomy_id": "28037",
    "original_partition": "1",
    "source_phenotype": "Pathogenic"
  },
  {
    "refseq_accession_version": "GCF_000158495.1",
    "strain_source_dbs": "",
    "strain_refseq": "strain=OXCC13",
    "taxonomy_id": "556269",
    "original_partition": "2",
    "source_phenotype": "No Pathogenic"
  },
  {
    "refseq_accession_version": "GCF_000336235.1",
    "strain_source_dbs": "",
    "strain_refseq": "strain=F0103",
    "taxonomy_id": "702439",
    "original_partition": "4",
    "source_phenotype": "No Pathogenic"
  }
]

```

## Corrected draft regeneration after placeholder fix

VERIFIED — Exact shell command:

```powershell
python -B docs/data/phase1_data_contract.py build --replace-draft
```

VERIFIED — Exit 0. Output:

```text
{
  "algorithm": "helixguard-phase1-v1",
  "artifact_sha256": {
    "data/manifests/bacterial_cohort_proposed.csv": "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a",
    "data/manifests/bacterial_main_later_overlaps.csv": "a60d712ce040f229ddaf710e751cf6da65897eb49a791425560f8f6f13c1709d",
    "data/manifests/bacterial_metadata_group_review.csv": "d8d597f476b499302666c6976d9e7d4e4fc602d2983414d5e024708555f2ca2c",
    "data/manifests/bacterial_selection_audit.csv": "968fbf90558f8be118e1c0585ece0a9718ffe92042ce526a86627ddc05cc818e",
    "docs/data/phase1_selection_summary.json": "bb2af54c5038af1dc624144cc46171e844e4de9077b5f4ef1e137094adf5c0b2"
  },
  "biosample_available_in_source": false,
  "cohort_organism_name_intersections": {
    "train__test": 2,
    "train__validation": 3,
    "validation__test": 0
  },
  "cohort_taxonomy_id_intersections": {
    "train__test": 2,
    "train__validation": 3,
    "validation__test": 0
  },
  "deterministic_reversed_input_check": "PASS",
  "eligible_component_representatives": 21051,
  "exclusion_reasons": {
    "metadata_component_crosses_official_partitions": 2,
    "metadata_component_has_conflicting_source_labels": 4,
    "metadata_component_nonrepresentative": 122,
    "not_selected_by_seeded_rank": 20051
  },
  "live_genome_resolution": "NOT_CHECKED",
  "main_later_overlap_partition_counts": {
    "1": 4,
    "2": 6,
    "4": 2,
    "5": 2
  },
  "main_later_overlap_records": 14,
  "metadata_components": 21054,
  "quotas": {
    "1": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "2": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "3": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "4": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "5": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    }
  },
  "seed": "20261106",
  "selected_assembly_levels": {
    "Chromosome": 10,
    "Complete Genome": 96,
    "Contig": 527,
    "Scaffold": 367
  },
  "selected_later_overlap_records": 0,
  "selected_missing_both_strain_fields": 3,
  "selected_origin_db_strings": {
    "ENA": 152,
    "ENA, ENA": 1,
    "ENA, ENA, ENA, ENA, NCBI": 1,
    "ENA, ENA, ENA, NCBI, Patric (diseases)": 1,
    "ENA, ENA, NCBI": 6,
    "ENA, ENA, NCBI, Patric (diseases)": 3,
    "ENA, NCBI": 184,
    "ENA, NCBI, Patric (diseases)": 135,
    "ENA, NCBI, Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "ENA, NCBI, Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "ENA, Patric (diseases)": 102,
    "ENA, Patric (diseases), Patric (diseases)": 3,
    "ENA, Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "Extremophile": 16,
    "Microbiome (HMP1)": 37,
    "NCBI": 45,
    "NCBI, Patric (diseases)": 32,
    "NCBI, Patric (diseases), Patric (diseases), Patric (diseases)": 2,
    "Patric (diseases)": 96,
    "Patric (diseases), Patric (diseases)": 3,
    "Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases), Patric (diseases)": 1,
    "Patric (microbiome)": 32,
    "Patric (microbiome), Microbiome (HMP1)": 21,
    "Patric (nonpathogen)": 21,
    "Patric (nonpathogen), Patric (microbiome)": 38,
    "Patric (nonpathogen), Patric (probiotic)": 2,
    "Patric (probiotic)": 60,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1,
    "Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic), Patric (probiotic)": 1
  },
  "selected_rows": 1000,
  "selected_split_counts": {
    "test": 200,
    "train": 600,
    "validation": 200
  },
  "selected_split_labels": {
    "test": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    },
    "train": {
      "No Pathogenic": 138,
      "Pathogenic": 462
    },
    "validation": {
      "No Pathogenic": 46,
      "Pathogenic": 154
    }
  },
  "selected_unique_organism_name_strings": 494,
  "selected_unique_taxonomy_ids": 494,
  "sequence_duplicate_and_homology_checks": "NOT_CHECKED_NO_SEQUENCE",
  "source_hashes": {
    "METADATA_2024strain.tsv": "7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc",
    "METADATA_PF2DB.tsv": "a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645"
  },
  "source_later_labels": {
    "No Pathogenic": 174,
    "Pathogenic": 3703
  },
  "source_later_rows": 3877,
  "source_main_labels": {
    "No Pathogenic": 4882,
    "Pathogenic": 16297
  },
  "source_main_rows": 21179,
  "source_partition_labels": {
    "1": {
      "No Pathogenic": 977,
      "Pathogenic": 3256
    },
    "2": {
      "No Pathogenic": 977,
      "Pathogenic": 3261
    },
    "3": {
      "No Pathogenic": 976,
      "Pathogenic": 3261
    },
    "4": {
      "No Pathogenic": 976,
      "Pathogenic": 3260
    },
    "5": {
      "No Pathogenic": 976,
      "Pathogenic": 3259
    }
  },
  "source_revision": "3837caf6710da5da3038f5d1246dd82ab26e003a",
  "test_status": "SEALED_FOR_MODEL_TUNING_NOT_ACCESS_CONTROLLED",
  "unknown_source_label_rows": 0,
  "validation_mode": "build",
  "window_count_decision": "UNRESOLVED_8_VERSUS_64_NOT_IMPLEMENTED"
}

```

## Final remote recheck

VERIFIED — Exact shell command:

```powershell
@'
import subprocess,json,os
remote='https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git'
for args in [['git','ls-remote','--symref',remote,'HEAD'],['git','ls-remote',remote]]:
 r=subprocess.run(args,capture_output=True,text=True,timeout=50,env={**os.environ,'GIT_TERMINAL_PROMPT':'0','GCM_INTERACTIVE':'Never'})
 print(json.dumps({'command':subprocess.list2cmdline(args),'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr}),flush=True)
 if r.returncode or r.stdout.strip(): raise SystemExit('STOP: remote verification failed or remote is no longer empty')
'@ | python -u -B -
```

VERIFIED — Exit 0. Output:

```text
{"command": "git ls-remote --symref https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git HEAD", "exit_code": 0, "stdout": "", "stderr": ""}
{"command": "git ls-remote https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git", "exit_code": 0, "stdout": "", "stderr": ""}

```

## Appending current project state

VERIFIED — Exact shell command:

```powershell
@'
from pathlib import Path
import hashlib
path=Path('PROJECT_STATE.md'); original=path.read_bytes(); backup=Path('docs/data/PROJECT_STATE_PHASE0_BASELINE.md').read_bytes()
assert original==backup and hashlib.sha256(original).hexdigest()=='5603cbc3b01fcd36b828d2829d6780d25de5607eb21f12fe82a59d8a75db58af'
update='''\n\n---\n\n# LATEST STATE — Phase 1 checkpoint (6 November 2026, Asia/Calcutta)\n\nVERIFIED — This appended checkpoint supersedes the historical Phase 0 status above without changing any original Phase 0 byte. Current phase: **Phase 1 complete; stopped awaiting explicit Phase 2 approval. Phase 2 not started.** All four PHASE0 audit reports remain byte-identical; original PROJECT_STATE.md is also preserved at docs/data/PROJECT_STATE_PHASE0_BASELINE.md. Baseline hashes are in docs/data/phase0_baseline_hashes.json.\n\nVERIFIED — Exact private origin: https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git (trailing hyphen). Working/Git root: D:/complete CSE/projects/capstone-final. Both ls-remote checks succeeded with exit 0 and no refs before initialization and again at phase end. Local Git initialized on main in the existing folder; no commit, staging or push. Corrected repository identity supersedes the earlier no-hyphen URL; historical reports were not edited.\n\nVERIFIED — Pinned public PathogenFinder2 metadata revision 3837caf6710da5da3038f5d1246dd82ab26e003a saved under data/source_metadata/ with DataPF2.md and LICENSE only. Main hash a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645; later hash 7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc. Source files are read-only and hash-checked. Counts unchanged: main 21,179 (16,297/4,882); later 3,877 (3,703/174). All 14 overlaps are explicitly flagged; later cohort is not independent. No BacSPaD was used this phase.\n\nVERIFIED — Proposed cohort: data/manifests/bacterial_cohort_proposed.csv; SHA-256 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a. Seed 20261106; algorithm helixguard-phase1-v1. Train 600 from partitions 1/2/4 (462 positive,138 negative); validation 200 from 3 (154/46); sealed test 200 from 5 (154/46). No official partition reassignment, score-based selection or synthetic uncertainty records. Full 21,179-row selection audit, 14-row overlap table and six-row group review are in data/manifests/.\n\nVERIFIED — Two strain-linked cross-partition rows and four opposite-label strain-group rows are excluded; source labels remain intact. Placeholder identity handling was corrected during draft review without changing the proposed cohort. Only metadata-level linkage is tested; two taxonomy IDs/organism strings still appear across selected train/test. No species-disjoint or sequence-independence claim.\n\nVERIFIED — Contract, selection report and provenance: docs/data/BACTERIAL_DATA_CONTRACT.md; BACTERIAL_COHORT_SELECTION_REPORT.md; DATA_SOURCE_PROVENANCE.md. Phase-end summary: PHASE1_REPOSITORY_DATA_CONTRACT.md. Exact commands/outcomes: docs/data/PHASE1_COMMAND_LOG.md. Final checks/inventories: docs/data/phase1_validation.json; all worktree hashes except self-hash: docs/data/phase1_artifact_hashes.json. Offline stdlib helper: docs/data/phase1_data_contract.py. No application implementation exists.\n\nRECOMMENDATION — Exact next action: WAIT for owner review of the contract, manifest/hash, six quarantined metadata records, taxonomy/source limitations and test policy, then explicit Phase 2 scope. Do not begin environment/model/genome work on inferred permission. Safe read-only resumption after reading the state and Phase 1 report:\n\n```powershell\ngit rev-parse --show-toplevel\ngit remote get-url origin\ngit status --short --branch\npython -B docs/data/phase1_data_contract.py check\n```\n\nUNRESOLVED — No official university statement was available. Live accession resolution, sequence quality/exact/homology leakage and BioSample joins are untested. Source-specific redistribution terms, model/runtime compatibility, CKKS fidelity and biological evidence validity remain gates. Eight-versus-64 windows is unresolved; no windowing implemented.\n\nVERIFIED — Environment unchanged: active Python 3.13.15, no packages installed or environments created; Phase 0 hardware/runtime limits still apply. No FASTA/model-weight/BacSPaD/viral/fungal downloads, embeddings, training, CKKS keys, application or PDA work, commits or pushes. No long-running job exists. Every later phase still requires approval.\n'''
with path.open('ab') as out: out.write(update.encode('utf-8'))
assert path.read_bytes().startswith(original)
print('APPENDED_PHASE1_CHECKPOINT_ORIGINAL_PREFIX_AND_SNAPSHOT_PRESERVED')
'@ | python -B -
```

VERIFIED — Exit 0. Output:

```text
APPENDED_PHASE1_CHECKPOINT_ORIGINAL_PREFIX_AND_SNAPSHOT_PRESERVED

```

## File-write tool actions

VERIFIED — `apply_patch` successfully created the offline metadata helper, added the group-review CSV output, corrected placeholder handling and added explicit derived-draft replacement, then created the three data documents and root Phase 1 report. These are tool operations, not shell subprocesses, so no numeric subprocess exit code exists. The data correction was not a Phase 0/source modification; selected cohort bytes remained unchanged. No other application/source scaffolding was created. This log itself was created with `apply_patch`; final inventories/hashes identify the exact resulting files.

## Final independent verification

VERIFIED — Exact final verification shell command is below. Its result and each nested command's exit code are persisted in `docs/data/phase1_validation.json`; it creates that receipt and the worktree hash manifest only after all checks pass. No file is silently repaired by this validator.

```powershell
@'
from pathlib import Path
import csv,hashlib,io,json,stat,subprocess,datetime
root=Path.cwd(); assert root.resolve()==Path(r'D:\complete CSE\projects\capstone-final').resolve()
sha=lambda payload:hashlib.sha256(payload).hexdigest()
checks={}; commands=[]
def run(args):
 r=subprocess.run(args,capture_output=True,text=True); commands.append({'command':subprocess.list2cmdline(args),'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr}); assert r.returncode==0,(args,r.stderr); return r.stdout.strip()
assert Path(run(['git','rev-parse','--show-toplevel'])).resolve()==root.resolve()
assert run(['git','branch','--show-current'])=='main'
assert run(['git','remote','get-url','origin'])=='https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git'
assert run(['git','remote','get-url','--push','origin'])=='https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git'
assert run(['git','rev-list','--all','--count'])=='0'
assert run(['git','diff','--cached','--name-only'])==''
run(['git','status','--short','--branch']); checks['git_identity_main_exact_origin_zero_commits_empty_index']='PASS'
recompute=run(['python','-B','docs/data/phase1_data_contract.py','check']); recomputed=json.loads(recompute); assert recomputed['deterministic_reversed_input_check']=='PASS'; checks['deterministic_byte_recomputation_and_reversed_input_order']='PASS'
baseline=json.loads(Path('docs/data/phase0_baseline_hashes.json').read_text(encoding='utf-8'))
for name,digest in baseline['baseline_sha256'].items():
 payload=Path(name).read_bytes()
 if name=='PROJECT_STATE.md':
  original=Path(baseline['state_preservation_path']).read_bytes(); assert len(original)==baseline['original_state_bytes']; assert sha(original)==digest; assert payload.startswith(original)
 else: assert sha(payload)==digest
checks['four_phase0_reports_unchanged_and_original_state_prefix_snapshot_preserved']='PASS'
receipt=json.loads(Path('docs/data/phase1_source_receipt.json').read_text(encoding='utf-8'))
for item in receipt['files']:
 p=Path('data/source_metadata')/item['name']; assert sha(p.read_bytes())==item['sha256']; assert p.stat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY
 if item['expected_sha256']: assert item['sha256']==item['expected_sha256']
checks['four_pinned_source_hashes_and_readonly_attributes']='PASS'
def rows(path,delimiter=','):
 with Path(path).open(encoding='utf-8-sig',newline='') as stream:
  result=list(csv.DictReader(stream,delimiter=delimiter))
 assert all(None not in r and all(v is not None for v in r.values()) for r in result); return result
main=rows('data/source_metadata/METADATA_PF2DB.tsv','\t'); later=rows('data/source_metadata/METADATA_2024strain.tsv','\t')
source={r['Assembly Accession RefSeq']:r for r in main}; later_ids={r['assembly_accession_refseq'] for r in later}
audit=rows('data/manifests/bacterial_selection_audit.csv'); cohort=rows('data/manifests/bacterial_cohort_proposed.csv'); overlaps=rows('data/manifests/bacterial_main_later_overlaps.csv'); review=rows('data/manifests/bacterial_metadata_group_review.csv')
assert len(main)==21179 and len(later)==3877 and len(audit)==21179 and len(cohort)==1000 and len(overlaps)==14 and len(review)==6
mapping={'Pathogenic':'PATHOGEN_CAPACITY_HUMAN_CONTEXT','No Pathogenic':'NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT'}
required={'record_id','genbank_accession_version','refseq_accession_version','organism','strain','taxonomy_id','source_phenotype','mapped_project_label','original_partition','proposed_split','sampling_seed','later_cohort_overlap','source_repository_revision','source_metadata_sha256','exclusion_uncertainty_reason'}
assert required.issubset(cohort[0]); assert len({r['refseq_accession_version'] for r in audit})==21179
for row in audit:
 raw=source[row['refseq_accession_version']]
 assert row['genbank_accession_version']==raw['Assembly Accession Genbank']
 assert row['source_phenotype']==raw['PathoPhenotype'] and row['mapped_project_label']==mapping[raw['PathoPhenotype']]
 assert row['original_partition']==raw['Partition']
 assert row['later_cohort_overlap']==str(row['refseq_accession_version'] in later_ids).lower()
 assert row['live_genome_resolution_status']=='NOT_CHECKED' and row['sequence_leakage_status']=='NOT_CHECKED_NO_SEQUENCE'
assert sum(r['later_cohort_overlap']=='true' for r in audit)==14
assert {r['refseq_accession_version'] for r in overlaps}==set(source)&later_ids
assert sum(r['later_cohort_overlap']=='true' for r in cohort)==0
assert len({r['metadata_component_id'] for r in cohort})==1000
assert {r['record_id'] for r in cohort}=={r['record_id'] for r in audit if r['selection_status']=='proposed'}
assert all(r['proposed_split']=='not_selected' and r['exclusion_uncertainty_reason'] for r in review)
checks['all_four_generated_csvs_parse_and_have_expected_counts']='PASS'
checks['independent_source_join_raw_labels_partitions_and_all_14_overlap_flags']='PASS'
checks['no_unknown_label_became_negative_and_no_synthetic_uncertain_rows']='PASS'
checks['unique_selected_metadata_components_and_six_quarantined_records']='PASS'
expected={'PHASE0_BACTERIA_DATA_AUDIT.md','PHASE0_MODEL_AND_CKKS_FEASIBILITY.md','PHASE0_REPOSITORY_AUDIT.md','PHASE0_SOLO_CRITICAL_PATH.md','PROJECT_STATE.md','PHASE1_REPOSITORY_DATA_CONTRACT.md','data/source_metadata/METADATA_PF2DB.tsv','data/source_metadata/METADATA_2024strain.tsv','data/source_metadata/DataPF2.md','data/source_metadata/LICENSE.PathogenFinder2.txt','data/manifests/bacterial_cohort_proposed.csv','data/manifests/bacterial_selection_audit.csv','data/manifests/bacterial_main_later_overlaps.csv','data/manifests/bacterial_metadata_group_review.csv','docs/data/BACTERIAL_DATA_CONTRACT.md','docs/data/BACTERIAL_COHORT_SELECTION_REPORT.md','docs/data/DATA_SOURCE_PROVENANCE.md','docs/data/phase1_data_contract.py','docs/data/phase1_source_receipt.json','docs/data/phase1_selection_summary.json','docs/data/PROJECT_STATE_PHASE0_BASELINE.md','docs/data/phase0_baseline_hashes.json','docs/data/PHASE1_COMMAND_LOG.md','docs/data/phase1_validation.json','docs/data/phase1_artifact_hashes.json'}
files={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and '.git' not in p.relative_to(root).parts}
pending={'docs/data/phase1_validation.json','docs/data/phase1_artifact_hashes.json'}
assert files==expected-pending,sorted(files.symmetric_difference(expected-pending))
assert not any(p.name=='__pycache__' for p in root.rglob('*') if '.git' not in p.relative_to(root).parts)
checks['exact_allowlisted_inventory_no_genomes_weights_packages_application_or_windowing']='PASS'
summary={'completed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'phase':'PHASE1_ONLY_STOPPED_PENDING_PHASE2_APPROVAL','checks':checks,'git_and_recompute_commands':commands,'expected_worktree_files':sorted(expected),'git_administrative_files':sorted(p.relative_to(root).as_posix() for p in (root/'.git').rglob('*') if p.is_file()),'source_rows':{'main':len(main),'later':len(later)},'csv_rows':{'proposal':len(cohort),'selection_audit':len(audit),'overlaps':len(overlaps),'group_review':len(review)},'source_and_artifact_hash_check':'PASS','all_tests_are_metadata_or_repository_checks':True,'model_ckks_application_tests_run':False}
with Path('docs/data/phase1_validation.json').open('x',encoding='utf-8',newline='\n') as out: json.dump(summary,out,indent=2); out.write('\n')
final_files=sorted(p for p in root.rglob('*') if p.is_file() and '.git' not in p.relative_to(root).parts)
identities={p.relative_to(root).as_posix():sha(p.read_bytes()) for p in final_files}
with Path('docs/data/phase1_artifact_hashes.json').open('x',encoding='utf-8',newline='\n') as out: json.dump({'hash_algorithm':'SHA256','excludes_own_self_hash':True,'files':identities},out,indent=2,sort_keys=True); out.write('\n')
assert {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and '.git' not in p.relative_to(root).parts}==expected
print(json.dumps({'checks':checks,'worktree_files':len(expected),'git_commands':[{'command':c['command'],'exit_code':c['exit_code']} for c in commands],'final_csv_rows':summary['csv_rows']},indent=2))
'@ | python -B -
```

