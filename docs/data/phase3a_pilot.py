"""Phase 3A bounded 20-record retrieval/QA utility. Stdlib only, no model imports."""
import argparse
from collections import Counter, defaultdict
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "data/reports"
MANIFESTS = ROOT / "data/manifests"
PILOT = MANIFESTS / "bacterial_pilot20_manifest.csv"
SUMMARY = REPORTS / "PHASE3A_QUALITY_SUMMARY.json"
LOG = REPORTS / "phase3a_commands.jsonl"
CACHE = ROOT / "data/genomes/pilot20_v1"
TOOL = ROOT / ".cache/tools/ncbi-datasets/datasets.exe"
SOURCE_SHA = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
BASELINE = "d8b35ebe24106f244c2f3f41cf30a9f8e385886f"
REMOTE = "https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git"
SEED = "20261107"
ALGORITHM = "helixguard-phase3a-pilot20-v1"
POS = "PATHOGEN_CAPACITY_HUMAN_CONTEXT"
NEG = "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT"
QUOTAS = {"1": {POS:5,NEG:2}, "2": {POS:5,NEG:2}, "4": {POS:5,NEG:1}}


def now(): return dt.datetime.now(dt.timezone.utc).isoformat()


def sha(path):
    with Path(path).open("rb") as stream: return hashlib.file_digest(stream,"sha256").hexdigest()


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    p=path.with_suffix(path.suffix+".writing")
    p.write_text(json.dumps(value,indent=2,ensure_ascii=True)+"\n",encoding="utf-8")
    os.replace(p,path)


def load(): return json.loads(SUMMARY.read_text(encoding="utf-8"))


def command(args,timeout=120,stdout_file=None):
    tick=time.perf_counter(); entry={"command":list(map(str,args)),"started_at_utc":now()}
    entry["display_command"]=subprocess.list2cmdline(entry["command"])
    try:
        result=subprocess.run(entry["command"],cwd=ROOT,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,
                              env={**os.environ,"GIT_TERMINAL_PROMPT":"0","GCM_INTERACTIVE":"Never"})
        entry.update(exit_code=result.returncode,stdout=result.stdout,stderr=result.stderr)
        if stdout_file is not None:
            assert not stdout_file.exists()
            stdout_file.write_text(result.stdout,encoding="utf-8")
    except Exception as error:
        entry.update(exit_code=None,error=repr(error),stdout="",stderr="")
    entry["elapsed_seconds"]=time.perf_counter()-tick
    REPORTS.mkdir(parents=True,exist_ok=True)
    with LOG.open("a",encoding="utf-8") as stream: stream.write(json.dumps(entry)+"\n")
    return entry


def checked(args,timeout=120):
    r=command(args,timeout); assert r["exit_code"]==0,r; return r["stdout"].rstrip("\r\n")


def write_csv(path,rows,fields=None):
    assert rows or fields
    fields=fields or list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)


def csv_rows(path):
    with path.open(encoding="utf-8",newline="") as stream: return list(csv.DictReader(stream))


def select_rows(training):
    selected=[]
    for partition,labels in QUOTAS.items():
        for label,quota in labels.items():
            candidates=[r.copy() for r in training if r["original_partition"]==partition and r["mapped_project_label"]==label]
            for row in candidates:
                text=f"{ALGORITHM}|{SEED}|{partition}|{label}|{row['record_id']}"
                row["pilot_sha256_rank"]=hashlib.sha256(text.encode("utf-8")).hexdigest()
            candidates.sort(key=lambda r:(r["pilot_sha256_rank"],r["record_id"]))
            assert len(candidates)>=quota
            selected.extend(candidates[:quota])
    return selected


def selection():
    assert Path.cwd().resolve()==ROOT
    assert not PILOT.exists() and not SUMMARY.exists()
    assert sha(MANIFESTS/"bacterial_cohort_proposed.csv")==SOURCE_SHA
    assert checked(["git","rev-parse","HEAD"])==BASELINE
    assert checked(["git","remote","get-url","origin"])==REMOTE
    assert checked(["git","diff","--cached","--name-only"])==""
    before={}
    for directory,dirs,names in os.walk(ROOT):
        dirs[:]=[d for d in dirs if d not in {".git",".venv",".cache",".model_cache",".hf_cache","__pycache__"}]
        for name in names:
            p=Path(directory)/name; rel=p.relative_to(ROOT).as_posix()
            if rel.startswith("data/reports/") or rel.startswith("data/genomes/"): continue
            before[rel]={"bytes":p.stat().st_size,"sha256":sha(p)}
    versions=checked([str(ROOT/".venv/Scripts/python.exe"),"-B","-c",
        "import importlib.metadata,json,sys; print(json.dumps({'python':sys.version,'executable':sys.executable,'base_prefix':sys.base_prefix,'packages':{d.metadata['Name']:d.version for d in importlib.metadata.distributions()}}))"])
    model=json.loads((ROOT/"environment/model_revision.json").read_text(encoding="utf-8"))
    for item in model["files"]:
        assert sha(Path(model["model_directory"])/item["name"])==item["sha256"]
    for example in [CACHE/"record/package.zip",CACHE/"record/summary.json",TOOL]:
        assert checked(["git","check-ignore","--no-index",str(example)])
    with (MANIFESTS/"bacterial_cohort_proposed.csv").open(encoding="utf-8",newline="") as stream:
        training=[row for row in csv.DictReader(stream) if row["proposed_split"]=="train"]
    assert len(training)==600 and {r["original_partition"] for r in training}=={"1","2","4"}
    chosen=select_rows(training); assert chosen==select_rows(list(reversed(training)))
    assert len(chosen)==len({r["record_id"] for r in chosen})==20
    desired={r["record_id"]:r for r in chosen}; raw_rows={}
    with (ROOT/"data/source_metadata/METADATA_PF2DB.tsv").open(encoding="utf-8",newline="") as stream:
        for row_number,row in enumerate(csv.DictReader(stream,delimiter="\t"),2):
            record="pf2_"+row["Assembly Accession RefSeq"]
            if record in desired:
                assert str(row_number)==desired[record]["source_row_number"]
                assert row["Assembly Accession Genbank"]==desired[record]["genbank_accession_version"]
                assert row["PathoPhenotype"]==desired[record]["source_phenotype"]
                raw_rows[record]=row
    assert len(raw_rows)==20
    for i,row in enumerate(chosen,1):
        raw=raw_rows[row["record_id"]]
        row.update(pilot_index=str(i),pilot_version=ALGORITHM,pilot_seed=SEED,pilot_source_manifest_sha256=SOURCE_SHA,
                   pilot_requested_accession=row["refseq_accession_version"] or row["genbank_accession_version"],
                   pilot_original_ftp_refseq=raw["FTP path refseq"],pilot_original_ftp_genbank=raw["FTP path genbank"],
                   pilot_original_metadata_json=json.dumps(raw,ensure_ascii=True,sort_keys=True))
    PILOT.parent.mkdir(parents=True,exist_ok=True); write_csv(PILOT,chosen)
    record={"phase":"PHASE3A","status":"SELECTION_FIXED_BEFORE_RETRIEVAL","created_at_utc":now(),
            "pilot_algorithm":ALGORITHM,"pilot_seed":SEED,"quotas":QUOTAS,
            "ranking_input":"helixguard-phase3a-pilot20-v1|20261107|<original_partition>|<mapped_project_label>|<record_id>",
            "ranking_order":"ascending SHA-256 hex, record_id collision tie; partition 1/2/4, positive then negative",
            "source_manifest_sha256":SOURCE_SHA,"pilot_manifest_sha256":sha(PILOT),"pilot_record_ids":[r["record_id"] for r in chosen],
            "selection_reversed_input_reproduction":"PASS","training_records_considered":600,
            "frozen_before":before,"inference_environment_before":json.loads(versions),
            "model_files_before":model["files"],"model_directory":model["model_directory"],
            "qa_policy":{"accepted_nucleotide_alphabet":"ACGTNRYSWKMBDHV","long_nonACGT_run_reporting_minimum":10,
                         "normalization":"uppercase for hash/statistics only; preserve every original FASTA byte; no base substitution/deletion",
                         "quality_cutoffs":"none; parse/alphabet/identity discrepancies are explicit flags",
                         "window_proxy_bases":2390,"eight_window_proxy_is_sufficient":False},
            "records":[],"no_model_execution_this_phase":True,"no_embeddings_or_training":True,"phase3b_started":False}
    write_json(SUMMARY,record)
    print(json.dumps({"status":record["status"],"quotas":QUOTAS,"manifest_sha256":record["pilot_manifest_sha256"],
                      "selected":[{k:r[k] for k in ["record_id","original_partition","source_phenotype","organism"]} for r in chosen]},indent=2),flush=True)


def download(url,path):
    assert not path.exists()
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".partial"); assert not tmp.exists()
    tick=time.perf_counter()
    with urllib.request.urlopen(urllib.request.Request(url,headers={"Accept-Encoding":"identity"}),timeout=60) as response, tmp.open("xb") as stream:
        status=response.status; final_url=response.geturl(); headers=dict(response.headers)
        assert status==200
        while block:=response.read(1024*1024): stream.write(block)
    if headers.get("Content-Length"): assert tmp.stat().st_size==int(headers["Content-Length"])
    os.replace(tmp,path)
    receipt={"url":url,"final_url":final_url,"http_status":status,"headers":headers,"retrieved_at_utc":now(),
             "bytes":path.stat().st_size,"sha256":sha(path),"elapsed_seconds":time.perf_counter()-tick}
    return receipt


def install_tool():
    state=load(); assert state["status"]=="SELECTION_FIXED_BEFORE_RETRIEVAL"
    receipt=download("https://ftp.ncbi.nlm.nih.gov/pub/datasets/command-line/v2/win64/datasets.exe",TOOL)
    assert TOOL.read_bytes()[:2]==b"MZ"
    signature=command(["pwsh","-NoProfile","-Command",f"Get-AuthenticodeSignature -LiteralPath '{TOOL}' | Select-Object Status,StatusMessage,@{{Name='Subject';Expression={{$_.SignerCertificate.Subject}}}} | ConvertTo-Json -Compress"])
    version=checked([TOOL,"version"])
    help_summary=checked([TOOL,"summary","genome","accession","--help"])
    help_download=checked([TOOL,"download","genome","accession","--help"])
    state["tool"]={**receipt,"path":str(TOOL),"version":version,"authenticode":signature,
                   "integrity_limit":"Official HTTPS URL, transport Content-Length and locally computed SHA-256; directory lists no published checksum/signature file. No independent upstream SHA-256 claimed.",
                   "summary_help":help_summary,"download_help":help_download}
    write_json(SUMMARY,state)
    print(json.dumps({"version":version,"bytes":receipt["bytes"],"sha256":receipt["sha256"],"signature":signature["stdout"],"download_help":help_download},indent=2),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["select","install-tool"])
    args=parser.parse_args()
    if args.stage=="select": selection()
    elif args.stage=="install-tool": install_tool()


if __name__=="__main__": main()
