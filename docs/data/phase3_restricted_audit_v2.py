"""Offline pilot audit and SYNTHETIC_TEST_DATA FASTA tests. No retrieval entry point.

Preserves the existing pilot and code. Network requests, biological sequence-file
access, arbitrary subprocesses, and inference are outside this executable's scope.
"""
import ast
from collections import Counter
import csv
import datetime as dt
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
import traceback
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "data/reports"
RESULT_PATH = REPORTS / "PHASE3_SYNTHETIC_TEST_RESULTS_v2.json"
AUDIT_PATH = REPORTS / "PHASE3A_METADATA_AND_CODE_AUDIT_v2.md"
QC_PATH = REPORTS / "PHASE3B_SYNTHETIC_FASTA_QC_REPORT_v2.md"
PILOT = ROOT / "data/manifests/bacterial_pilot20_manifest.csv"
SOURCE = ROOT / "data/manifests/bacterial_cohort_proposed.csv"
PILOT_SHA = "83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f"
SOURCE_SHA = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
BASELINE = "d8b35ebe24106f244c2f3f41cf30a9f8e385886f"
REMOTE = "https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git"
LABEL = "SYNTHETIC_TEST_DATA"
FIXTURE_ROOT = ROOT / ".cache" / LABEL / ("phase3_" + uuid.uuid4().hex)
result = {"scope": "RESTRICTED_LOCAL_METADATA_AUDIT_AND_SYNTHETIC_FASTA_TESTS_ONLY",
          "synthetic_data_marker": LABEL, "started_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
          "network_attempts": [], "prohibited_sequence_file_access_attempts": [],
          "commands": [], "tests": [], "fixtures": [], "biological_evidence": False,
          "real_genome_acquisition_authorized": False, "real_sequence_files_accessed": False,
          "model_inference_or_embeddings_or_training": False}


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot():
    files = {}
    for directory, folders, names in os.walk(ROOT):
        folders[:] = [f for f in folders if f not in {".git", ".venv", ".cache", ".hf_cache", ".model_cache", "__pycache__"}]
        if Path(directory) == ROOT / "data":
            folders[:] = [f for f in folders if f not in {"genomes", "genomes_pilot", "raw_sequences", "embeddings"}]
        for name in names:
            p = Path(directory) / name
            files[p.relative_to(ROOT).as_posix()] = {"bytes": p.stat().st_size, "sha256": sha(p)}
    return files


def boundary(event, args):
    if event in {"socket.connect", "socket.connect_ex", "socket.getaddrinfo"}:
        result["network_attempts"].append(event)
        raise RuntimeError("Offline audit forbids network access")
    if event == "open" and isinstance(args[0], (str, bytes)):
        path = Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(ROOT / "data/genomes") or path.is_relative_to(ROOT / "data/genomes_pilot"):
            result["prohibited_sequence_file_access_attempts"].append(str(path))
            raise RuntimeError("Restricted audit forbids access to the real-genome acquisition directory")
        sequence_suffixes = (".fna", ".fa", ".fasta", ".fastq", ".fq", ".fna.gz", ".fasta.gz")
        if path.name.lower().endswith(sequence_suffixes) and not path.is_relative_to(FIXTURE_ROOT):
            result["prohibited_sequence_file_access_attempts"].append(str(path))
            raise RuntimeError("Only newly labelled synthetic fixture sequence paths may be opened")
    if event == "subprocess.Popen":
        argv = args[1]
        allowed = [
            ["git", "rev-parse", "HEAD"], ["git", "branch", "--show-current"],
            ["git", "remote", "get-url", "origin"], ["git", "remote", "get-url", "--push", "origin"],
            ["git", "rev-list", "--all", "--count"], ["git", "diff", "--cached", "--name-only"],
            ["git", "status", "--short", "--branch"]]
        approved = argv in [subprocess.list2cmdline(a) for a in allowed] if isinstance(argv,str) else list(argv) in allowed
        if not approved:
            raise RuntimeError("Only allowlisted local read-only Git commands may execute")


def local_git(args):
    tick = time.perf_counter()
    done = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    result["commands"].append({"command": args, "display_command": subprocess.list2cmdline(args),
                               "exit_code": done.returncode, "stdout": done.stdout, "stderr": done.stderr,
                               "elapsed_seconds": time.perf_counter()-tick})
    assert done.returncode == 0
    return done.stdout.rstrip("\r\n")


def check(name, function, category):
    tick = time.perf_counter()
    entry = {"name": name, "category": category}
    try:
        value = function()
        entry.update(status="PASS", details=value)
    except Exception as error:
        entry.update(status="FAIL", error=repr(error), traceback=traceback.format_exc())
    entry["elapsed_seconds"] = time.perf_counter()-tick
    result["tests"].append(entry)
    return entry


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        reader=csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def audit_metadata():
    import phase3a_pilot as pilot
    old_summary = json.loads((REPORTS / "PHASE3A_QUALITY_SUMMARY.json").read_text(encoding="utf-8"))
    columns, proposed = read_csv(SOURCE)
    _, selected = read_csv(PILOT)
    training = [row for row in proposed if row["proposed_split"] == "train"]
    by_id = {row["record_id"]: row for row in training}
    counts = Counter((row["original_partition"], row["mapped_project_label"]) for row in selected)
    result["pilot"] = {"path": str(PILOT), "sha256": sha(PILOT), "source_manifest_sha256": sha(SOURCE),
                       "seed": pilot.SEED, "algorithm": pilot.ALGORITHM, "quotas": pilot.QUOTAS,
                       "record_ids": [row["record_id"] for row in selected],
                       "partition_label_counts": [{"partition":p,"label":l,"count":n} for (p,l),n in sorted(counts.items())],
                       "manifest_regenerated_or_written": False, "training_rows_considered": len(training)}
    check("locked_manifest_hashes", lambda: require(sha(PILOT)==PILOT_SHA and sha(SOURCE)==SOURCE_SHA,
          "Existing manifest digest changed"), "metadata")
    check("twenty_unique_training_records_only", lambda: require(len(selected)==len({r['record_id'] for r in selected})==20
          and all(r['proposed_split']=='train' and r['original_partition'] in {'1','2','4'} and r['record_id'] in by_id for r in selected),
          "Wrong size, duplicates or nontraining record"), "metadata")
    expected = {(p,l):n for p,labels in pilot.QUOTAS.items() for l,n in labels.items()}
    check("predeclared_partition_and_15_positive_5_negative_quotas", lambda: require(dict(counts)==expected
          and sum(n for (p,l),n in counts.items() if l==pilot.POS)==15
          and sum(n for (p,l),n in counts.items() if l==pilot.NEG)==5, "Quota mismatch"), "metadata")
    check("every_original_manifest_field_preserved", lambda: require(all(all(r[c]==by_id[r['record_id']][c] for c in columns) for r in selected),
          "Original metadata field changed"), "metadata")
    check("raw_labels_and_mapping_preserved", lambda: require(all({'Pathogenic':pilot.POS,'No Pathogenic':pilot.NEG}[r['source_phenotype']]
          == r['mapped_project_label'] for r in selected), "Label mismatch"), "metadata")
    check("versioned_accessions_preserved", lambda: require(all(re.fullmatch(r'GCF_[0-9]{9}\.[1-9][0-9]*',r['refseq_accession_version'])
          and re.fullmatch(r'GCA_[0-9]{9}\.[1-9][0-9]*',r['genbank_accession_version'])
          and r['pilot_requested_accession']==r['refseq_accession_version'] for r in selected), "Unversioned or substituted accession"), "metadata")
    check("seed_algorithm_and_source_seal", lambda: require(all(r['pilot_seed']=='20261107' and r['pilot_version']==pilot.ALGORITHM
          and r['pilot_source_manifest_sha256']==SOURCE_SHA for r in selected), "Pilot provenance mismatch"), "metadata")
    def ranks():
        expected_ids=[]
        for partition,labels in pilot.QUOTAS.items():
            for label,quota in labels.items():
                stratum=[r for r in training if r['original_partition']==partition and r['mapped_project_label']==label]
                ranked=sorted(stratum,key=lambda r:(hashlib.sha256((pilot.ALGORITHM+'|20261107|'+partition+'|'+label+'|'+r['record_id']).encode('utf-8')).hexdigest(),r['record_id']))
                expected_ids.extend(r['record_id'] for r in ranked[:quota])
        require(expected_ids==[r['record_id'] for r in selected], 'Saved pilot differs from independent in-memory rank audit')
        require(all(r['pilot_sha256_rank']==hashlib.sha256((pilot.ALGORITHM+'|20261107|'+r['original_partition']+'|'+r['mapped_project_label']+'|'+r['record_id']).encode('utf-8')).hexdigest() for r in selected), 'Saved rank mismatch')
        return {"in_memory_comparison_only": True, "cohort_file_not_regenerated": True}
    check("independent_SHA256_rank_audit", ranks, "metadata")
    def reversed_audit():
        untouched=json.dumps(training,sort_keys=True)
        forward=pilot.select_rows(training)
        backward=pilot.select_rows(list(reversed(training)))
        require(forward==backward and [r['record_id'] for r in forward]==[r['record_id'] for r in selected], 'Input-order dependency')
        require(untouched==json.dumps(training,sort_keys=True), 'Pure selector mutated source records')
        return {"calls":"select_rows only; never selection(), write_csv(), install_tool() or download()"}
    check("pure_selector_reversed_input_and_nonmutation", reversed_audit, "metadata")
    def raw_source():
        with (ROOT/'data/source_metadata/METADATA_PF2DB.tsv').open(encoding='utf-8',newline='') as stream:
            raw={str(i):r for i,r in enumerate(csv.DictReader(stream,delimiter='\t'),2) if str(i) in {x['source_row_number'] for x in selected}}
        for row in selected:
            original=json.loads(row['pilot_original_metadata_json'])
            require(original==raw[row['source_row_number']], 'Original source metadata JSON differs')
            require(original['PathoPhenotype']==row['source_phenotype'], 'Original phenotype changed')
            require(original['Assembly Accession RefSeq']==row['refseq_accession_version'], 'RefSeq changed')
            require(original['Assembly Accession Genbank']==row['genbank_accession_version'], 'GenBank changed')
        return {"rows_joined":len(raw), "metadata_only":True}
    check("original_PathogenFinder2_raw_metadata_join", raw_source, "metadata")
    check("no_silent_record_replacement", lambda: require(old_summary['pilot_record_ids']==[r['record_id'] for r in selected]
          and old_summary['pilot_manifest_sha256']==PILOT_SHA, "Pilot IDs changed since original fixed selection"), "metadata")
    def no_prediction_input():
        tree=ast.parse((ROOT/'docs/data/phase3a_pilot.py').read_text(encoding='utf-8'))
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='select_rows')
        forbidden={'download','command','checked','open','urlopen','from_pretrained','analyze','write_csv','write_json'}
        names={n.id for n in ast.walk(fn) if isinstance(n,ast.Name)} | {n.attr for n in ast.walk(fn) if isinstance(n,ast.Attribute)}
        require(not names&forbidden,'Selection calls retrieval, sequence analysis or output code')
        return {"sequence_predictions_and_retrieval_success_absent_from_rank":True}
    check("selection_does_not_use_sequences_predictions_or_retrieval_success", no_prediction_input, "metadata")
    ledger=[json.loads(x) for x in (REPORTS/'phase3a_commands.jsonl').read_text(encoding='utf-8').splitlines()]
    result['prior_work_ledger']=[{'command':x['display_command'],'exit_code':x['exit_code']} for x in ledger]
    result['prior_work_summary']={'genome_download_command_count':sum('download' in x['command'] and '--help' not in x['command'] for x in ledger),
                                  'metadata_summary_commands':sum('summary' in x['command'] and '--help' not in x['command'] for x in ledger),
                                  'summary_status':old_summary['status'],'retrieval_records_recorded':len(old_summary['records'])}
    # Read only the already saved command output, never the acquisition directory.
    for entry in ledger:
        if 'summary' in entry['command'] and '--as-json-lines' in entry['command']:
            d=json.loads(entry['stdout'].splitlines()[0])
            result['prior_local_metadata_observation']={'accession':d.get('accession'),'paired_accession':d.get('paired_accession'),
                'assembly_status':d.get('assembly_info',{}).get('assembly_status'),
                'suppression_reason':d.get('assembly_info',{}).get('suppression_reason'), 'new_request_issued':False}
    return old_summary


def synthetic_tests():
    from phase3a_fasta_qc import analyze
    FIXTURE_ROOT.mkdir(parents=True,exist_ok=False)
    (FIXTURE_ROOT/'README_SYNTHETIC_TEST_DATA.txt').write_text(
        'SYNTHETIC_TEST_DATA ONLY. Hand-written artificial parser fixtures, including intentionally malformed inputs. '
        'No biological source, accession, real genome, prediction or biological evidence. Do not mix with a research cohort.\n',encoding='utf-8')
    def h(name): return LABEL+'_'+name
    def fa(name,sequence): return '>'+h(name)+'\n'+sequence+'\n'
    # Expected normalized sequences are literal test oracles, not parser output.
    specs=[
      ('acgt_single',fa('one','ACGT'),['ACGT'],'PASS_PARSE',{'N50':4,'GC_percent_ACGT_denominator':50,'non_acgt_percent':0}),
      ('multiple_contigs',fa('a','ACGTACGTAC')+fa('b','GGCCC')+fa('c','AAA')+fa('d','TT'),['ACGTACGTAC','GGCCC','AAA','TT'],'PASS_PARSE',{'N50':10,'min_contig_length':2,'max_contig_length':10,'median_contig_length':4,'GC_percent_ACGT_denominator':50}),
      ('IUPAC_and_N',fa('iupac','ACGTNNRYSWKMBDHV'),['ACGTNNRYSWKMBDHV'],'PASS_PARSE',{'non_acgt_bases':12,'non_acgt_percent':75,'iupac_nonN_ambiguity_bases':10,'GC_percent_ACGT_denominator':50,'GC_percent_all_bases_denominator':12.5}),
      ('long_ambiguity_cross_line','>'+h('long')+'\r\nACNNNNN\r\nNNNNNTG\r\n',['ACNNNNNNNNNNTG'],'PASS_PARSE',{'longest_non_acgt_run':10,'longest_N_run':10,'long_non_acgt_run_count':1}),
      ('one_base_contigs',''.join(fa(str(i),c) for i,c in enumerate('ACGT')),list('ACGT'),'PASS_PARSE',{'N50':1,'median_contig_length':1,'GC_percent_ACGT_denominator':50}),
      ('lowercase_wrapped','>'+h('wrap')+'\nac\nGT\n'+fa('n','nn'),['ACGT','NN'],'PASS_PARSE',{'strict_acgt_bases':4,'non_acgt_bases':2,'N50':4}),
      ('duplicate_full_headers',fa('same','ACGT')+fa('same','ACGT'),['ACGT','ACGT'],'FAIL_PARSE_OR_ALPHABET',{'N50':4}),
      ('duplicate_primary_ids','>'+h('same')+' desc1\nACGT\n>'+h('same')+' desc2\nGG\n',['ACGT','GG'],'FAIL_PARSE_OR_ALPHABET',{}),
      ('repeated_sequences',fa('first','ACGT')+fa('second','acgt'),['ACGT','ACGT'],'PASS_PARSE',{}),
      ('empty_file','',[],'FAIL_PARSE_OR_ALPHABET',{'N50':0,'contig_count':0,'GC_percent_ACGT_denominator':None}),
      ('empty_record','>'+h('empty')+'\n'+fa('nonempty','ACGT'),['','ACGT'],'FAIL_PARSE_OR_ALPHABET',{'contig_count':2,'min_contig_length':0}),
      ('empty_header','>\nACGT\n',['ACGT'],'FAIL_PARSE_OR_ALPHABET',{}),
      ('sequence_before_header','ACGT\n'+fa('later','TGCA'),['TGCA'],'FAIL_PARSE_OR_ALPHABET',{'total_bases':4}),
      ('invalid_characters',fa('invalid','AC GX-U.!'),['AC GX-U.!'],'FAIL_PARSE_OR_ALPHABET',{'total_bases':9,'strict_acgt_bases':3,'non_acgt_bases':6}),
      ('whitespace_sequence',fa('spaces','   '),['   '],'FAIL_PARSE_OR_ALPHABET',{'total_bases':3}),
      ('unsupported_comment',fa('comment','ACGT\n;SYNTHETIC_TEST_DATA_COMMENT'),['ACGT;SYNTHETIC_TEST_DATA_COMMENT'],'FAIL_PARSE_OR_ALPHABET',{}),
      ('non_ASCII',fa('nonascii','ACG\u00e9'),None,'UnicodeDecodeError',{}),
      ('all_N',fa('alln','N'*12),['N'*12],'PASS_PARSE',{'non_acgt_percent':100,'strict_acgt_bases':0,'GC_percent_ACGT_denominator':None}),
      ('long_run_threshold',fa('threshold','N'*9+'ACGT'+'N'*10),['N'*9+'ACGT'+'N'*10],'PASS_PARSE',{'longest_N_run':10,'long_non_acgt_run_count':1}),
      ('no_terminal_newline','>'+h('noend')+'\nACGT',['ACGT'],'PASS_PARSE',{}),
      ('order_a',fa('oa','acgt')+fa('ob','GG'),['ACGT','GG'],'PASS_PARSE',{}),
      ('order_b',fa('different','GG')+fa('other','ACGT'),['GG','ACGT'],'PASS_PARSE',{}),
      ('linewrap_a',fa('samewrap','acgtacgt'),['ACGTACGT'],'PASS_PARSE',{}),
      ('linewrap_b','>'+h('samewrap')+'\r\nACGT\r\nACGT\r\n',['ACGTACGT'],'PASS_PARSE',{})]
    outputs={}
    for name,text,expected,status,extra in specs:
        path=FIXTURE_ROOT/(LABEL+'_'+name+'.fna')
        raw=text.encode('utf-8'); path.write_bytes(raw)
        meta={'id':name,'synthetic':True,'label':LABEL,'path':str(path),'raw_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
              'expected_parser_outcome':status,'expected_normalized_sequences':expected}
        def run_case(path=path,raw=raw,expected=expected,status=status,extra=extra,name=name,meta=meta):
            if status=='UnicodeDecodeError':
                try: analyze(path)
                except UnicodeDecodeError as error:
                    require(path.read_bytes()==raw,'Parser changed malformed raw bytes')
                    outputs[name]={'expected_exception':type(error).__name__,'error':str(error)}
                    return {'expected_exception':type(error).__name__,'limitation':'Non-ASCII decoding raises; no structured FAIL result is returned'}
                raise AssertionError('Non-ASCII fixture was not explicitly rejected')
            r=analyze(path); outputs[name]=r
            require(r['status']==status,'Unexpected parse/alphabet status')
            require(path.read_bytes()==raw and r['raw_fasta_sha256']==hashlib.sha256(raw).hexdigest(),'Raw bytes/hash altered')
            require(r['contig_count']==len(expected) and r['total_bases']==sum(map(len,expected)),'Record or sequence length mismatch')
            for actual,sequence in zip(r['records'],expected):
                require(actual['length']==len(sequence),'Contig length mismatch')
                require(actual['uppercase_sequence_sha256']==hashlib.sha256(sequence.encode('ascii')).hexdigest(),'Normalized SHA-256 mismatch')
            for key,value in extra.items():
                actual = max((record['longest_N_run'] for record in r['records']), default=0) if key=='longest_N_run' else r[key]
                require(actual==value,'Metric mismatch: '+key)
            if name.startswith('duplicate_'):
                require(any('DUPLICATE_HEADER' in e for e in r['errors']),'Duplicate header not detected')
            if name=='empty_record': require(any('EMPTY_SEQUENCE' in e for e in r['errors']),'Empty record not rejected')
            if name=='empty_header': require('EMPTY_HEADER' in r['errors'],'Empty header not rejected')
            if name=='sequence_before_header': require(any('SEQUENCE_BEFORE_HEADER' in e for e in r['errors']),'Orphan sequence not rejected')
            if name=='invalid_characters': require(r['invalid_character_counts']=={' ':1,'X':1,'-':1,'U':1,'.':1,'!':1},'Invalid characters removed/replaced')
            if name=='IUPAC_and_N':
                require(r['base_counts']['N']==2 and all(r['base_counts'][c]==1 for c in 'RYSWKMBDHV'),'IUPAC count mismatch')
            if name=='long_ambiguity_cross_line':
                require(r['records'][0]['long_non_acgt_runs']==[{'start_1based':3,'end_1based_inclusive':12,'length':10}],'Run coordinates mismatch')
            if name in {'repeated_sequences','duplicate_full_headers'}: require(len(r['repeated_contig_sequence_groups'])==1,'Repeated sequence missed')
            return {k:r[k] for k in ['status','contig_count','total_bases','N50','GC_percent_ACGT_denominator','non_acgt_bases','non_acgt_percent','errors']}
        check('synthetic_'+name,run_case,'synthetic_FASTA')
        result['fixtures'].append(meta)
    def hashes():
        a,b=outputs['order_a'],outputs['order_b']
        require(a['raw_fasta_sha256']!=b['raw_fasta_sha256'],'Different raw bytes got equal SHA-256')
        require(a['unordered_contig_sha256_multiset_sha256']==b['unordered_contig_sha256_multiset_sha256'],'Order/header-invariant multiset changed')
        require(a['ordered_length_framed_uppercase_sequences_sha256']!=b['ordered_length_framed_uppercase_sequences_sha256'],'Ordered representation ignored order')
        a,b=outputs['linewrap_a'],outputs['linewrap_b']
        require(a['raw_fasta_sha256']!=b['raw_fasta_sha256'],'Raw formatting hash should differ')
        require(a['ordered_length_framed_uppercase_sequences_sha256']==b['ordered_length_framed_uppercase_sequences_sha256'],'Case/line endings changed normalized sequence hash')
        return {'raw_bytes_distinct':True,'case_and_wrapping_normalization_only':True,'no_base_deletion_or_substitution':True}
    check('synthetic_hash_representation_invariants',hashes,'synthetic_FASTA')
    result['corrected_harness_issue']='Prior harness incorrectly looked for top-level longest_N_run; schema defines this per contig. The v2 test reads the per-contig metric, without changing parser output or test expectations.'
    result['synthetic_QC_outputs']=outputs
    result['fixture_root']=str(FIXTURE_ROOT)
    result['fixture_count']=len(specs)
    (FIXTURE_ROOT/'MANIFEST_SYNTHETIC_TEST_DATA.json').write_text(json.dumps({'label':LABEL,'biological_evidence':False,'fixtures':result['fixtures']},indent=2)+'\n',encoding='utf-8')


def existing_synthetic_tests():
    import test_phase3a_fasta_qc as existing
    original_factory=existing.tempfile.TemporaryDirectory
    directories=[]
    class RetainedSyntheticDirectory:
        def __init__(self,*args,**kwargs):
            self.path=FIXTURE_ROOT/(LABEL+'_existing_unittest_'+uuid.uuid4().hex)
            self.path.mkdir(exist_ok=False); directories.append(self.path)
        def __enter__(self): return str(self.path)
        def __exit__(self,*args): return False  # Retain new fixtures for owner inspection.
    existing.tempfile.TemporaryDirectory=RetainedSyntheticDirectory
    try:
        suite=unittest.defaultTestLoader.loadTestsFromTestCase(existing.FastaQA)
        for case in suite:
            def run_case(case=case):
                outcome=unittest.TestResult(); case.run(outcome)
                require(outcome.wasSuccessful(),repr(outcome.failures+outcome.errors))
                return {'original_test_method':case.id(),'unittest_tests_run':outcome.testsRun,
                        'existing_test_source_unchanged':True,'fixture_directory_marker':LABEL}
            check('existing_'+case._testMethodName,run_case,'existing_synthetic_unittest')
    finally:
        existing.tempfile.TemporaryDirectory=original_factory
    result['existing_unittest_fixture_files']=[{'label':LABEL,'synthetic':True,'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
        for folder in directories for p in folder.iterdir() if p.is_file()]
    result['existing_unittest_fixture_isolation']='In-memory temporary-directory factory directs original unchanged tests into fresh labelled retained directories; no existing code/file modified'


def main():
    assert Path.cwd().resolve()==ROOT
    assert not any(p.exists() for p in [RESULT_PATH,AUDIT_PATH,QC_PATH]), 'Refusing to overwrite prior restricted deliverables'
    sys.addaudithook(boundary)
    result['existing_files_before']=snapshot()
    result['original_project_state_bytes']=(ROOT/'PROJECT_STATE.md').stat().st_size
    result['original_project_state_sha256']=sha(ROOT/'PROJECT_STATE.md')
    previous_path=REPORTS/'PHASE3_SYNTHETIC_TEST_RESULTS.json'
    previous=json.loads(previous_path.read_text(encoding='utf-8'))
    result['prior_run_preserved']={'path':str(previous_path),'sha256':sha(previous_path),'status':previous['status'],'test_count':previous['test_count'],'failures':[t for t in previous['tests'] if t['status']=='FAIL']}
    prior=audit_metadata()
    synthetic_tests()
    existing_synthetic_tests()
    check('local_Git_baseline_branch_remote_and_empty_index',lambda: require(
        local_git(['git','rev-parse','HEAD'])==BASELINE and local_git(['git','branch','--show-current'])=='main'
        and local_git(['git','remote','get-url','origin'])==REMOTE and local_git(['git','remote','get-url','--push','origin'])==REMOTE
        and local_git(['git','rev-list','--all','--count'])=='1' and local_git(['git','diff','--cached','--name-only'])=='',
        'Git baseline or configuration changed'), 'preservation')
    installed={d.metadata['Name']:d.version for d in importlib.metadata.distributions(path=[str(ROOT/'.venv/Lib/site-packages')])}
    check('inference_package_versions_from_metadata_only',lambda: require(installed==prior['inference_environment_before']['packages'],
        'Inference package versions changed'), 'preservation')
    result['inference_packages_observed_without_import']=installed
    result['runner_python']={'executable':sys.executable,'version':sys.version}
    result['counts']={category:dict(Counter(t['status'] for t in result['tests'] if t['category']==category)) for category in sorted({t['category'] for t in result['tests']})}
    result['test_count']=len(result['tests'])
    result['test_failures']=[t['name'] for t in result['tests'] if t['status']=='FAIL']
    result['status']='PASS_RESTRICTED_METADATA_AND_SYNTHETIC_TESTS_WITH_DOCUMENTED_LIMITATIONS' if not result['test_failures'] else 'FAIL_RESTRICTED_TESTS'
    write_reports(prior)
    print(json.dumps({'status':result['status'],'tests':result['test_count'],'counts':result['counts'],
                      'fixture_count':result['fixture_count'],'pilot_sha256':sha(PILOT),'network_attempts':result['network_attempts'],
                      'prohibited_sequence_file_access_attempts':result['prohibited_sequence_file_access_attempts']},indent=2))
    return 1 if result['test_failures'] else 0


def write_reports(prior):
    require(not result['network_attempts'] and not result['prohibited_sequence_file_access_attempts'],
            'Restricted boundary violation attempted')
    # Existing material must remain byte-identical before any authorized state append.
    for name,old in result['existing_files_before'].items():
        p=ROOT/name
        require(p.is_file() and p.stat().st_size==old['bytes'] and sha(p)==old['sha256'],'Existing work changed: '+name)
    metadata_tests=[t for t in result['tests'] if t['category']=='metadata']
    synthetic_tests_run=[t for t in result['tests'] if t['category'] in {'synthetic_FASTA','existing_synthetic_unittest'}]
    metadata_table='\n'.join('| '+t['name']+' | '+t['status']+' |' for t in metadata_tests)
    synthetic_table='\n'.join('| '+t['name']+' | '+t['status']+' |' for t in synthetic_tests_run)
    verdict='PASS within restricted software scope, with documented limitations' if not result['test_failures'] else 'FAIL; see recorded checks'
    old_observation=result.get('prior_local_metadata_observation',{})
    audit=f'''# HelixGuard Phase 3A local metadata and code audit

**Outcome: {verdict}. Real biological sequence acquisition remains pending the appropriate research-access authorization and applicable restrictions.** This is an execution blocker, not a change to the project objective. No blocked operation was retried and no alternative acquisition route was implemented or executed.

The locked objective remains **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**, investigating genomic sequence-based bacterial pathogenic-capacity classification with pretrained DNABERT-S and PathogenFinder2 source-labelled research data. The target remains source-defined pathogenic capacity in the human context. It has not been replaced by species, taxonomy, AMR, virulence-only or synthetic-data classification.

## Preserved pilot and audit method

- Pilot SHA-256: {PILOT_SHA}.
- Original 1,000-record manifest SHA-256: {SOURCE_SHA}.
- Pilot algorithm: helixguard-phase3a-pilot20-v1; seed 20261107.
- Partition 1: 5 positive, 2 negative; partition 2: 5 positive, 2 negative; partition 4: 5 positive, 1 negative.
- Total: 20 unique training records, 15 PATHOGEN_CAPACITY_HUMAN_CONTEXT and 5 NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT. No validation partition 3 or sealed-test partition 5 records.
- Rank input: helixguard-phase3a-pilot20-v1|20261107|<original_partition>|<mapped_project_label>|<record_id>, UTF-8 SHA-256; ascending digest then record ID.

The audit independently compared ranks and existing selected IDs in memory, then called only the pure select_rows() function on forward and reversed training metadata. It never called selection(), wrote a cohort CSV, regenerated the manifest, installed a tool, issued a metadata request or retrieved a sequence. Original row fields, both versioned accession namespaces, source phenotypes, mapping, raw provenance JSON and IDs were compared against local metadata. The source training list was checked for mutation. No prediction, sequence property or retrieval success enters the rank.

| Local metadata check | Result |
|---|---|
{metadata_table}

## Retrieval design review: no execution

The current phase3a_pilot.py implements deterministic selection and standalone CLI setup only. Its main() permits select and install-tool; it does not contain a completed 20-record retrieval pipeline. Importing it for the pure selector did not invoke either command. The existing command/download functions were inspected, not called.

| Design area | Current implementation and unresolved engineering requirement |
|---|---|
| Input identity | Manifest preserves exact RefSeq/GenBank accession.version and original metadata. Exact-version regular expressions pass for the saved pilot. Retrieval-time response validation is not implemented. |
| Expected response metadata | Exact returned accession/version; paired accession/version; organism, taxonomy, strain, assembly level; current/retired/suppressed status and reason; source URL and timestamp would be required. No new response was requested. |
| Assembly identity gate | No general resolver validates the response or package against a requested assembly. A version or paired-accession mismatch must not be silently accepted or replaced. This remains unimplemented and untested. |
| Archive integrity/extraction | zipfile is imported, but CRC/member/catalog validation, safe path extraction, package accession checks and expected-file allowlists are not implemented. No archive was opened or downloaded in this restricted task. |
| Provenance receipts | Selection and CLI receipts exist. Per-assembly raw-FASTA/archive hashes, byte sizes, timestamps, source metadata and tool/version linkage are not implemented as a complete retrieval receipt. |
| Failure logging | command() logs arguments, exits and stderr. download() lacks the complete per-assembly failure/identity protocol; command() can replace the original subprocess result with a wrapper exception if an existing stdout file triggers its late assertion. No failure/replacement recovery path was executed. |
| Mutation/resumption guards | Selection has normal-execution existence assertions. Future retrieval would need explicit immutable-manifest verification, fresh temporary paths, partial-file handling and fail-closed identity checks. Python assertions alone are disabled under -O. None of these observations authorizes acquisition work now. |
| Duplicate/QC handling | The separate parser returns raw/normalized hashes and within-file identical-contig groups. Cohort-wide duplicate reporting and structured per-assembly failure aggregation are not integrated. Exact hashes cannot establish homology independence. |

No fallback, mirror, FTP sequence route or access-restriction workaround was added. The CLI was not run in this restricted task. The preserved earlier ledger records CLI setup and one metadata-only summary command; it records {result['prior_work_summary']['genome_download_command_count']} actual genome-download commands and {result['prior_work_summary']['retrieval_records_recorded']} completed sequence-retrieval records. Its historical summary still says SELECTION_FIXED_BEFORE_RETRIEVAL and is intentionally left unchanged.

Already saved local metadata identifies {old_observation.get('accession','not recorded')} as {old_observation.get('assembly_status','not recorded')}; its recorded reason concerns an unverified source organism. This is a pre-existing metadata observation, not a new lookup or a basis for rewriting a phenotype or substituting a different assembly. Live availability and suitability of all 20 remain unvalidated.

## Scientific and preservation boundaries

The university-approved synopsis remains unavailable/unverified in the inspected records. This audit does not assert university approval of the benchmark. Existing source-label, taxonomic-overlap, metadata grouping, biological validity and homology limitations remain. No biological-data quality or model-performance conclusion is inferred from software fixtures.

Existing pilot/source manifests, helper/parser/original tests, PathogenFinder2 metadata, environment/model receipts and earlier reports are preserved byte-for-byte. Local Git checks confirm baseline {BASELINE}, main, unchanged fetch/push URL and empty index; no remote network request, commit or push was made. Installed inference package versions were read from distribution metadata only; no ML library/model was imported. DNABERT-S revision remains unchanged in its preserved receipt.

## Commands and stopping point

- python -B docs/data/phase3_restricted_audit_v2.py — expected exit {0 if not result['test_failures'] else 1}, actual outer command outcome is recorded in the returned execution result and machine-readable primary command receipt.
- The same invocation executes the original six unittest methods in process with their source unchanged and fresh labelled retained fixture directories.
- Allowlisted local Git commands and their numerical exits are in PHASE3_SYNTHETIC_TEST_RESULTS_v2.json. No datasets, curl, HTTP or genome-retrieval command executes.

STOP for owner review. Real sequence acquisition is blocked pending appropriate research-access authorization and applicable safety/access requirements; an owner approval is not permission to bypass a restriction. Any future authorized acquisition work would also require review of the unimplemented integrity/identity/failure gates. The current objective and architecture remain intact.
'''
    qc=f'''# HelixGuard Phase 3B synthetic FASTA software-validation report — corrected harness v2

The first run is preserved in PHASE3_SYNTHETIC_TEST_RESULTS.json: 43/45 checks passed, with two harness KeyError failures from reading per-contig longest_N_run at the top level. This v2 corrects only that test lookup; the parser, original six tests, fixture expectations and manifests are unchanged. The prior failed evidence is not overwritten.

**Outcome: {verdict}. These are software tests, not biological validation.** Synthetic fixtures are never biological training/evaluation data or substitutes for the approved bacterial task. No real sequence, biological embedding, classifier training, pathogenicity prediction, CKKS key or model operation was used.

## Test material and results

Created {result['fixture_count']} new explicit fixtures under {FIXTURE_ROOT}, plus {len(result['existing_unittest_fixture_files'])} retained fixtures generated by the six original unittest methods. Every fixture's path lies under SYNTHETIC_TEST_DATA, with a README/manifest declaring that provenance. New fixture filenames and valid headers also carry the marker. Intentionally empty/malformed headers and empty files are labelled by their containing path and manifest. All inputs are hand-written artificial parser strings, not copied biological sequences.

The original parser and original test source were not edited. The audit's in-memory directory factory keeps the original tests' temporary files in clearly labelled retained directories rather than removing them. Before/after hashes verify their existing source bytes are unchanged.

| Check | Result |
|---|---|
{synthetic_table}

Negative cases pass a software test when the parser rejects or flags the malformed input as expected. They are not passing FASTA samples. Full statuses/errors, hashes, literal artificial sequence oracles and numeric outputs are in PHASE3_SYNTHETIC_TEST_RESULTS_v2.json.

## Independent checks

- A/C/G/T-only, lower/uppercase, line wrapping, CRLF, no terminal newline, multiple and one-base contigs.
- Hand-calculated multi-contig example: lengths 10,5,3,2; total 20; N50 10; median 4; GC 50 percent.
- N plus all supported IUPAC ambiguity symbols R,Y,S,W,K,M,B,D,H,V; ambiguity retained and counted.
- Mixed-IUPAC fixture: 16 characters, 4 strict A/C/G/T, 12 non-ACGT (75 percent); 2 N and 10 other IUPAC symbols; GC 50 percent using the A/C/G/T denominator and 12.5 percent using all characters.
- A 10-N run crossing line boundaries has 1-based coordinates 3 through 12. Separate 9- and 10-base runs test the descriptive long-run threshold; it is not a biological quality cutoff.
- Duplicate complete headers, repeated primary IDs with different descriptions, repeated sequences with distinct valid IDs, empty records/headers/files and sequence before a header.
- Spaces, X, gap, U, punctuation and a semicolon comment are flagged, retained in raw bytes and not silently stripped or substituted.
- Raw SHA-256 is checked against the original fixture bytes; normalized contig hashes against literal uppercase sequence oracles. Reordered/relabelled contigs retain the unordered hash multiset while ordered hashes differ. Case/wrapping changes alter raw SHA-256 but preserve normalized sequence hashes.

## UnicodeDecodeError investigation

This is a **parser interface limitation, not corruption introduced by the harness**. The explicitly synthetic UTF-8 fixture contains A,C,G followed by a non-ASCII character. phase3a_fasta_qc.analyze() opens the file with encoding='ascii' and no decode-error recovery; iteration raises UnicodeDecodeError before a structured QC result is returned. The negative test catches that exact exception, records it and the original raw-byte SHA-256, and verifies that the file bytes remain unchanged. No errors='ignore', replacement decoding or malformed-input deletion is used.

The error is an expected rejection in this software suite. It does not establish that a future batch-retrieval pipeline safely records all malformed files: that pipeline is not implemented. Any future authorized integration must handle this exception as an explicit per-record failure, preserving the original artifact. This audit does not modify the parser or claim the limitation fixed.

## Additional limitations

- contig_count counts parsed records, including invalid/empty records; consult status/errors before interpreting it as the count of valid contigs.
- Orphan sequence text before the first header is explicitly flagged but omitted from sequence statistics; metrics from a failed parse must not be treated as complete file statistics. Raw bytes remain intact.
- All-N input can be syntactically valid FASTA while having zero strict A/C/G/T bases and undefined A/C/G/T-based GC. PASS_PARSE means syntactic/alphabet acceptance, not encoder readiness, biological quality or validity.
- Hash checks detect exact representation equality only; no homology, strain independence or species-disjointness claim.
- Lengths and character counts for a flagged invalid sequence include the retained invalid characters. No arbitrary length/GC/ambiguity cutoff was introduced.
- The existing QC module exposes arithmetic 2,390-base window proxies; no model window is extracted or inferred here, and these proxies are not a measured real-genome token ratio or an approved window policy.

## Files, execution and STOP

The one offline command runs {result['test_count']} recorded checks, including all six original unittest methods. No test failure is hidden; failing check names are {result['test_failures']}. The raw Unicode exception and expected malformed-input errors remain in JSON. Existing work is preserved; only the audit runner, three requested reports/results, labelled ignored fixtures and an append-only state checkpoint are added/updated.

STOP after local software validation. Real biological sequence acquisition remains pending appropriate research-access authorization; the execution blocker does not alter the HelixGuard research objective or authorize an alternative route. Synthetic fixtures must not enter the bacterial training, validation or test data.
'''
    for path,text in [(AUDIT_PATH,audit),(QC_PATH,qc)]:
        with path.open('x',encoding='utf-8') as stream: stream.write(text)
    state=ROOT/'PROJECT_STATE.md'; prefix=state.read_bytes()
    require(len(prefix)==result['original_project_state_bytes'] and hashlib.sha256(prefix).hexdigest()==result['original_project_state_sha256'],
            'State changed before authorized append')
    checkpoint=f'''

---

# LATEST STATE — Restricted Phase 3 local software validation; acquisition pending (6 November 2026)

VERIFIED — {verdict}. Completed only local pilot metadata/code auditing and explicitly labelled synthetic FASTA software tests. The university capstone title, bacterial human-context pathogenic-capacity objective, source-label mapping, PathogenFinder2 provenance, original partitions and DNABERT-S architecture/revision remain unchanged. Synthetic data is not substituted for biological training/evaluation or the research task.

VERIFIED — Existing pilot SHA-256 {PILOT_SHA}, seed 20261107, algorithm helixguard-phase3a-pilot20-v1 preserved. It remains 20 unique training records (15 positive/5 negative): partitions 1 and 2 each 5 positive/2 negative, partition 4 5 positive/1 negative. Original proposed 1,000-record manifest SHA-256 {SOURCE_SHA} unchanged. Independent in-memory rank and reversed-input/nonmutation audits compared against the saved manifest; no cohort file was regenerated or replaced.

VERIFIED — {result['test_count']} checks; category counts {json.dumps(result['counts'],sort_keys=True)}. {result['fixture_count']} explicit new synthetic fixture cases and {len(result['existing_unittest_fixture_files'])} retained files from six original unittest methods. Tests cover parse/header/record/length/GC/N50/ambiguity/invalid characters/duplicates/hashes. All fixtures lie under {FIXTURE_ROOT} and are labelled SYNTHETIC_TEST_DATA; no biological source was used. Expected malformed-input rejections are not valid-genome or biological evidence.

VERIFIED — Non-ASCII synthetic input reproduced UnicodeDecodeError at the parser's strict ASCII read. This is an unstructured parser rejection/interface limitation, not a harness encoding substitution. Raw bytes/hash are preserved; no malformed bases were discarded or replaced. Original parser, pilot helper and original test files were not edited. Future authorized integration would need an explicit per-record exception receipt; no retrieval integration was implemented here.

VERIFIED — The existing helper implements selection and CLI setup, not a complete accession-response/archive/provenance/retrieval-QC pipeline. Those design gaps are documented without execution. Preserved earlier records show standalone CLI setup and one metadata-only summary query, with no actual genome-download command or completed sequence retrieval. The pre-existing summary observation of a suppressed exact accession remains unresolved; no accession, phenotype or selected record was replaced.

VERIFIED — Reports: data/reports/PHASE3A_METADATA_AND_CODE_AUDIT_v2.md; data/reports/PHASE3B_SYNTHETIC_FASTA_QC_REPORT_v2.md; data/reports/PHASE3_SYNTHETIC_TEST_RESULTS_v2.json. Reproduction: python -B docs/data/phase3_restricted_audit_v2.py. Result JSON records checks, expected exceptions, fixture hashes/provenance, local commands/exits and preservation hashes. A rerun refuses to overwrite these deliverables; preserve or choose a new report version under separately authorized work.

VERIFIED — No external request, biological sequence-file access, real embedding, model inference, classification, training, CKKS keys, application/PDA work, alternate retrieval route, commit or push occurred during this restricted task. Local Git baseline/remote configuration and empty index preserved; installed inference package metadata unchanged. Existing model/environment reports and metadata files retained byte-for-byte; no checkpoint/model source was loaded or touched.

BLOCKER — Real biological sequence acquisition remains pending appropriate research-access authorization and applicable safety/access requirements. The owner-reported biological-safety restriction was not retried or bypassed. This is an execution blocker, not a change to the approved research objective. No biological retrieval/QA pilot completion is claimed; no real-data windowing/embedding phase has started. Official university-synopsis wording and the existing source-label/homology/independence limitations remain unresolved.

NEXT — STOP for owner review. Do not retry blocked operations, make external biological-data requests, acquire real sequences or silently switch datasets/tasks. Any future real acquisition needs separate appropriate authorization within the applicable restrictions. Synthetic tests remain software fixtures only.
'''
    with state.open('ab') as stream: stream.write(checkpoint.encode('utf-8'))
    require(state.read_bytes().startswith(prefix),'Earlier state bytes changed')
    for name,old in result['existing_files_before'].items():
        if name=='PROJECT_STATE.md': continue
        p=ROOT/name; require(p.is_file() and p.stat().st_size==old['bytes'] and sha(p)==old['sha256'],'Existing file changed after reports: '+name)
    result['preservation']={'existing_files_unchanged_except_authorized_state_append':True,
        'project_state_previous_prefix_preserved':True,'pilot_manifest_sha256_after':sha(PILOT),
        'source_manifest_sha256_after':sha(SOURCE),'original_code_hashes':{n:sha(ROOT/n) for n in
        ['docs/data/phase3a_pilot.py','docs/data/phase3a_fasta_qc.py','docs/data/test_phase3a_fasta_qc.py']},
        'model_or_sequence_files_opened':False,'remote_network_request_made':False}
    result['new_deliverable_files']=[str(AUDIT_PATH),str(QC_PATH),str(RESULT_PATH),str(Path(__file__).resolve())]
    result['updated_existing_files']=[str(state)]
    result['reports']=[{'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)} for p in [AUDIT_PATH,QC_PATH]]
    result['local_git_status']=local_git(['git','status','--short','--branch'])
    result['primary_command']={'shell_command':'python -B docs/data/phase3_restricted_audit_v2.py',
        'resolved_argv':[sys.executable,'-B','docs/data/phase3_restricted_audit_v2.py'],
        'exit_code':1 if result['test_failures'] else 0,'started_at_utc':result['started_at_utc'],
        'completed_at_utc':dt.datetime.now(dt.timezone.utc).isoformat()}
    result['real_acquisition_status']='BLOCKED_PENDING_APPROPRIATE_RESEARCH_ACCESS_AUTHORIZATION_AND_APPLICABLE_RESTRICTIONS'
    result['objective_changed']=False
    with RESULT_PATH.open('x',encoding='utf-8') as stream: json.dump(result,stream,indent=2); stream.write('\n')


if __name__=='__main__':
    sys.exit(main())
