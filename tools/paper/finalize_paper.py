"""Build/check publication tables from saved evidence; never fits or evaluates a model."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / 'paper/generated'
SOURCES = {
    'holdout': 'outputs/v2_holdout_RESULT.json',
    'development': 'outputs/v2_dev_comparison.json',
    'audit': 'data/reports/post_hoc_corrections/overlap_audit.json',
    'pilot': 'data/reports/pilot/pilot_permutation_null_post_hoc.json',
    'mutation': 'data/reports/neurosymbolic/mutation_study.json',
    'familiarity': 'outputs/v2_familiarity_evidence_corrected.json',
}


def load():
    return {key: json.loads((ROOT / path).read_text(encoding='utf-8')) for key, path in SOURCES.items()}


def table(name, caption, columns, body, *, wide=False, note=''):
    env = 'table*' if wide else 'table'
    return ('% Generated from saved evidence by tools/paper/finalize_paper.py\n'
            f'\\begin{{{env}}}[t]\n\\caption{{{caption}}}\n\\label{{tab:{name}}}\n'
            '\\centering\n\\small\n'
            f'\\begin{{tabular}}{{{columns}}}\n\\toprule\n' + body +
            '\\bottomrule\n\\end{tabular}\n' +
            (f'\n\\par\\smallskip\\parbox{{' + ('\\textwidth' if wide else '\\columnwidth') +
             '}{\\footnotesize ' + note + '}\n' if note else '') + f'\\end{{{env}}}\n')


def fmt_ci(value, ci):
    return f'{value:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]'


def artifacts():
    d = load()
    with (ROOT / 'data/manifests/v2/bacterial_v2_roles.csv').open(encoding='utf-8') as handle:
        roles = list(csv.DictReader(handle))
    lines = ['Role & $n$ & P & N & Constraint \\\\\n\\midrule\n']
    labels = [('train','Training','421 genera'), ('selection','Selection','genus-disjoint'),
              ('calibration_unseen','Calib., unseen','genus-disjoint'),
              ('calibration_seen','Calib., seen','group-disjoint'), ('unused','Unused','excluded from fitting')]
    for key, label, constraint in labels:
        rows = [r for r in roles if r['role'] == key]
        pos = sum(r['label'] == 'Pathogenic' for r in rows)
        lines.append(f'{label} & {len(rows):,} & {pos:,} & {len(rows)-pos:,} & {constraint} \\\\\n')
    lines.append('\\midrule\nHoldout & 200 & 144 & 56 & 84 genera \\\\\n')
    out = {'roles.tex': table('roles','Data roles; P/N denote source positive/negative labels.',
                             '@{}lrrrl@{}',''.join(lines),note='Retained development: 9,067; active development: 7,952. The 200-record holdout is separate.')}

    lines = ['Model & Selection & Calib.\\ unseen & Calib.\\ seen \\\\\n'
             '& $n=1{,}200$ & $n=552$ & $n=600$ \\\\\n\\midrule\n']
    names = [('Frozen v2','v2a: frozen DNABERT-S + linear head'),
             ('Tuned v2','v2: tuned DNABERT-S (LoRA A) + joint head'),
             ('6-mer','v2: canonical 6-mer + linear head')]
    for name, key in names:
        vals = [d['development'][key]['sets'][s]['auroc'] for s in ('selection','calibration_unseen','calibration_seen')]
        lines.append(name + ' & ' + ' & '.join(f'{v:.3f}' for v in vals) + ' \\\\\n')
    out['development.tex'] = table('development','Development AUROC; these sets informed model or policy choices.',
                                  '@{}lccc@{}',''.join(lines),note='Selection chose adapter/epoch; unseen calibration also informed head choice. Full intervals are in Supplement S1.')

    lines = ['Metric & v1 & Frozen v2 & Tuned v2 \\\\\n\\midrule\n']
    models = d['holdout']['results']['all_200']['models']
    ci = d['holdout']['bootstrap']['auroc_ci95']
    lines.append('AUROC [95\\% CI] & ' + ' & '.join(fmt_ci(models[m]['auroc'],ci[m]) for m in ('v1','v2a','v2')) + ' \\\\\n')
    for label, key in [('AUPRC','auprc'),('Accuracy','accuracy'),('Sensitivity','sensitivity'),('Specificity','specificity'),('Macro-F1','macro_f1'),('MCC','mcc'),('Brier $\\downarrow$','brier'),('ECE(10) $\\downarrow$','ece10'),('Operating threshold','threshold')]:
        lines.append(label + ' & ' + ' & '.join(f'{models[m][key]:.3f}' for m in ('v1','v2a','v2')) + ' \\\\\n')
    lines.append('TP/TN/FP/FN & ' + ' & '.join('/'.join(str(models[m]['confusion'][c]) for c in ('tp','tn','fp','fn')) for m in ('v1','v2a','v2')) + ' \\\\\n')
    lines.append('\\midrule\n\\multicolumn{4}{l}{\\emph{Post hoc strata: nearest-development sketch-estimated ANI}} \\\\\n')
    sub = d['audit']['holdout_subsets_corrected']['vs_retained_development']
    for key, label in [('ani_lt_0.95','$<0.95$'),('ani_0.95_to_0.98','$0.95$--$<0.98$'),('ani_ge_0.98','$\\ge0.98$')]:
        r = sub[key]
        lines.append(f"{label}; $n={r['n']}$, P/N={r['positives']}/{r['negatives']} & " +
                     ' & '.join(fmt_ci(r['auroc_'+m],r['auroc_'+m+'_ci95_group_bootstrap']) for m in ('v1','v2a','v2')) + ' \\\\\n')
    out['holdout.tex'] = table('holdout','Original holdout results ($n=200$, P/N=144/56) and separately labelled post hoc AUROC strata.',
                              '@{}lccc@{}',''.join(lines),wide=True,
                              note='Full-cohort intervals use the original 5,000-resample group bootstrap; stratum intervals use the later audit (2,000 resamples). The stratum reference is all 9,067 retained records, including unused records. TP/TN/FP/FN are true positives/true negatives/false positives/false negatives. Strata were defined after inspecting the holdout; they are not confirmatory tests.')

    lines = ['Case & $n$ & Flat & Order & Count & Full \\\\\n\\midrule\n']
    for key, label in [('completeness','Missing parts'),('order_balance','Order/balance'),('hierarchy_binding','Hierarchy/binding')]:
        r = d['mutation']['overall'][key]
        vals = [r[v] for v in ('FLAT_RULES','FSM','STACK_DISABLED','FULL_PDA')]
        lines.append(f'{label} & {vals[0][1]} & ' + ' & '.join(f'{v[0]}/{v[1]}' for v in vals) + ' \\\\\n')
    vals = [d['mutation']['overall_benign_false_alarms'][v] for v in ('FLAT_RULES','FSM','STACK_DISABLED','FULL_PDA')]
    lines.append('Benign flags & 12 & ' + ' & '.join(f'{v[0]}/{v[1]}' for v in vals) + ' \\\\\n')
    out['verifier.tex'] = table('verifier','Controlled annotation-event corruptions: detections; final row: false alarms.',
                              '@{}lrcccc@{}',''.join(lines),note='Three reference bundles; self-authored cases. The comparators deliberately omit checks present in the full verifier.')

    pilots = [('Fungi, held-out genus','fungi_all','all'),('Virus, $\\ge2{,}000$ bases','virus_ge2000_primary','all'),
              ('Virus, vertebrate-host negatives','virus_ge2000_primary','human_vs_vertebrate_negatives'),
              ('Virus, $\\ge6{,}000$ bases','virus_ge6000_sensitivity','all')]
    lines = ['Dataset & $n$ (P/N) & DNABERT-S AUROC [95\\% CI] & 4-mer AUROC [95\\% CI] \\\\\n\\midrule\n']
    for label, run, subset in pilots:
        a,b = [d['pilot']['runs'][run][subset+'|'+f] for f in ('dnabert_s','kmer4_baseline')]
        lines.append(f"{label} & {a['n']} ({a['positives']}/{a['n']-a['positives']}) & " +
                     ' & '.join(fmt_ci(r['auroc_unseen_clade'],r['auroc_ci95_group_bootstrap']) for r in (a,b)) + ' \\\\\n')
    out['pilots.tex'] = table('pilots','Exploratory pilots: leave-one-family-out for viruses and leave-one-genus-out for fungi.',
                             '@{}lccc@{}',''.join(lines),wide=True,
                             note='Frozen base encoder and class-balanced ridge head. Intervals bootstrap clades over saved out-of-fold scores; they do not cover all fitting/selection variation. The 307-record row fits within that subset. Labels are human-host association (virus) or curated human-pathogen status (fungi). Exploratory permutation diagnostics and their assumptions are in Supplement S3.')

    # Full supplementary development and pilot results, including every actual draw count.
    lines = ['Model / set & $n$ & AUROC [95\\% CI] \\\\\n\\midrule\n']
    for name,key in names:
        for s in ('selection','calibration_unseen','calibration_seen'):
            r=d['development'][key]['sets'][s]
            lines.append(f"{name} / {s.replace('_',' ')} & {r['n']} & {fmt_ci(r['auroc'],r['auroc_ci95'])} \\\\\n")
    out['supp_development.tex'] = table('suppdev','Complete development AUROC intervals.','@{}lrc@{}',''.join(lines))
    lines=['Analysis / features & $n$ & AUROC & Null 95th & $B$ & $p$ \\\\\n\\midrule\n']
    for run,rows in d['pilot']['runs'].items():
        for key,r in rows.items():
            domain = {'fungi_all': 'Fungi', 'virus_ge2000_primary': 'Virus 2 kb',
                      'virus_ge6000_sensitivity': 'Virus 6 kb'}[run]
            subset, features = key.split('|')
            label = domain + (' / vertebrate negatives' if subset != 'all' else ' / all')
            label += ' / ' + {'dnabert_s': 'DNABERT-S', 'kmer4_baseline': '4-mer'}[features]
            lines.append(f"{label} & {r['n']} & {r['auroc_unseen_clade']:.3f} & {r['null_p95']:.3f} & {r['permutations']} & {r['p_value_label_permutation']:.3f} \\\\\n")
    out['supp_permutations.tex']=table('suppnull','Exploratory global-label randomisation; actual Monte Carlo draw counts.',
                                     '@{}lrrrrr@{}',''.join(lines),wide=True)
    return out


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_tables():
    for name,expected in artifacts().items():
        assert (GEN/name).read_text(encoding='utf-8')==expected, f'table changed: {name}'


def check():
    check_tables()
    d=load()
    assert d['holdout']['decision']=='NOT_PROMOTED_V1_REMAINS_ACTIVE'
    sub=d['audit']['holdout_subsets_corrected']['vs_retained_development']
    assert sum(sub[k]['n'] for k in ('ani_lt_0.95','ani_0.95_to_0.98','ani_ge_0.98'))==200
    assert sum(b['n'] for b in d['familiarity']['bands_exact_lookup'])==2352
    baseline=json.loads((ROOT/'paper/finalization_baseline.json').read_text())
    for path,r in baseline['protected'].items():
        assert sha(ROOT/path)==r['sha256'],f'protected artifact changed: {path}'
    tex=(ROOT/'paper/helixguard_ieee.tex').read_text()
    assert tex.count('\\input{generated/')==5
    assert tex.count('\\begin{table')==0 # five generated environments only
    assert 'Privacy-Preserving AI-Based Pathogen Detection' in tex
    combined=tex+'\n'+ '\n'.join((GEN/name).read_text() for name in ('roles.tex','development.tex','holdout.tex','verifier.tex','pilots.tex'))
    labels=set(re.findall(r'\\label\{([^}]+)\}',combined))
    assert set(re.findall(r'\\ref\{([^}]+)\}',combined)) <= labels
    refs=(ROOT/'paper/references.tex').read_text()
    cited=[]
    for keys in re.findall(r'\\cite\{([^}]+)\}',tex):
        for key in keys.split(','):
            if key not in cited:cited.append(key)
    listed=re.findall(r'\\bibitem\{([^}]+)\}',refs)
    assert cited==listed,'bibliography must match first-citation order without unused or missing entries'
    assert len(listed)==len(set(listed))
    assert 'true ANI' not in combined and 'true nearest' not in combined
    html=(ROOT/'frontend/index.html').read_text()
    assert 'Novel genomes AUROC' not in html and '0.892' not in html
    assert '0.938' in html and '52 / 30 / 118' in html
    for _,rows in d['pilot']['runs'].items():
        for _,r in rows.items():
            b=r['permutations']; k=r['p_value_label_permutation']*(b+1)-1
            assert 0<=k<=b and abs(k-round(k))<1e-8
    print(f'PASS: seven source-derived tables, five main tables, {len(baseline["protected"])} protected hashes, pilot denominators, UI and ordered references')


def seal():
    check()
    paths=[ROOT/'paper/helixguard_ieee.tex',ROOT/'paper/helixguard_ieee.pdf',ROOT/'paper/helixguard_supplement.tex',ROOT/'paper/helixguard_supplement.pdf']
    paths+=list(GEN.glob('*.tex'))
    paths += [ROOT/p for p in SOURCES.values()]
    paths += list((ROOT/'figures').glob('fig_final_*.pdf'))
    paths += [ROOT/p for p in ('tools/paper/finalize_paper.py','tools/paper/build_figures.py',
                              'tools/paper/check_pdf.py','paper/FINALIZATION_NOTES.md','paper/references.tex',
                              'paper/finalization_baseline.json','docs/training/CAPSTONE_MODEL_CARD_V2_CORRECTED.md',
                              'docs/data/V2_DATA_SHEET_CORRECTED.md','docs/V2_DELIVERABLES_INDEX.md',
                              'docs/references/FINAL_CITATION_CHECK.md','HELIXGUARD_COMPLETE_PROJECT_GUIDE.md',
                              'README.md','figures/README.md','docs/application/CLI_API_GUIDE.md',
                              'docs/NEUROSYMBOLIC_DESIGN_AND_EVIDENCE.md','docs/CAPSTONE_BACTERIAL_COMPLETION_PLAN.md',
                              'data/reports/pilot/pilot_permutation_null_post_hoc.md','tools/pilot/post_hoc_null.py',
                              'tests/analysis/test_familiarity_lookup.py','tests/analysis/test_pipeline_v2.py',
                              'tests/paper/test_publication_consistency.py','paper/CHANGELOG_POST_HOC_CORRECTIONS.md')]
    paths += [ROOT/p for p in ('frontend/index.html','frontend/app.js','src/helixguard/analysis/contracts_v2.py','src/helixguard/analysis/assessment_v2.py','src/helixguard/analysis/reporting_v2.py')]
    data={'date':'2026-11-13','kind':'ADDITIVE_PUBLICATION_FINALIZATION','original_experiment_unchanged':True,
          'authors':'mock data retained at user request; replace before submission',
          'sources':SOURCES,'artifacts':{str(p.relative_to(ROOT)).replace('\\','/'):sha(p) for p in sorted(set(paths))}}
    (ROOT/'paper/finalization_manifest.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print('Wrote additive finalization_manifest.json; original evidence manifest unchanged')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('command',choices=['build','check','seal']);args=ap.parse_args()
    if args.command=='build':
        GEN.mkdir(parents=True,exist_ok=True)
        for name,text in artifacts().items():(GEN/name).write_text(text,encoding='utf-8')
        print('Built publication tables from saved JSON/CSV; no model inference')
    elif args.command=='check':check()
    else:seal()
