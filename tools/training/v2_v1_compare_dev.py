#!/usr/bin/env python3
"""Fair development-data head-to-head: v1 vs v2 on the SAME genomes (selection + calibration sets), restricted to
genomes that are NOT among v1's 1,000 manifest accessions (so v1 never trained or tuned on them).

v1 features are extracted with v1's exact method (16 windows, 2,000 bases, fp32 deterministic, v1 normalization/head/threshold).
No holdout, no promotion cohort.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import torch  # noqa: E402

from helixguard.training import dnabert_v2 as d  # noqa: E402
from helixguard.training.calibration import Calibrator, sigmoid  # noqa: E402
from helixguard.training.logistic import metrics as score_metrics  # noqa: E402

spec = importlib.util.spec_from_file_location("v1fb", ROOT / "tools/data/build_feature_bundles.py")
v1fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v1fb)

CACHE = ROOT / ".cache/v2/v1_on_dev"
CACHE.mkdir(parents=True, exist_ok=True)
roles = list(csv.DictReader(open(ROOT / "data/manifests/v2/bacterial_v2_roles.csv", encoding="utf-8")))
v1_accessions = {r["accession"] for r in csv.DictReader(open(ROOT / "data/manifests/bacterial_capstone_acquisition_receipt.csv", encoding="utf-8"))}
SETS = {n: [r for r in roles if r["role"] == n and r["accession"] not in v1_accessions]
        for n in ("selection", "calibration_unseen", "calibration_seen")}


def v1_features() -> None:
    todo = [r for rows in SETS.values() for r in rows if not (CACHE / f"{r['accession']}.npy").is_file()]
    print(f"v1 feature extraction for {len(todo)} genomes", flush=True)
    if not todo:
        return
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    tokenizer, model = d.load_encoder("cuda")
    model.eval()
    for i, r in enumerate(todo, start=1):
        windows = v1fb.candidate_windows(v1fb.fasta_contigs(ROOT / r["local_path"]), count=16, target_bases=2000)
        windows = [v1fb._fit_token_budget(w, tokenizer) for w in windows]
        parts = []
        for off in range(0, len(windows), 8):
            enc = tokenizer(windows[off:off + 8], padding=True, truncation=False, return_special_tokens_mask=True, return_tensors="pt")
            enc = {k: v.to("cuda") for k, v in enc.items()}
            with torch.no_grad():
                hidden = model(input_ids=enc["input_ids"], attention_mask=enc["attention_mask"])[0]
                keep = enc["attention_mask"].bool() & ~enc["special_tokens_mask"].bool()
                parts.append(((hidden * keep.unsqueeze(-1)).sum(1) / keep.sum(1, keepdim=True)).cpu().numpy())
        vec = np.concatenate(parts).astype(np.float32).mean(axis=0, dtype=np.float64).astype(np.float32)
        np.save(CACHE / f"{r['accession']}.npy", vec)
        if i % 100 == 0:
            print(f"{i}/{len(todo)}", flush=True)


def auroc(y, s):
    r = rankdata(s)
    n1, n0 = y.sum(), (1 - y).sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main() -> int:
    v1_features()
    head = np.load(ROOT / "outputs/capstone_experiment_v1/dnabert_s_logistic_weights.npy").astype(np.float64)
    norm = np.load(ROOT / "outputs/capstone_experiment_v1/dnabert_s_logistic_normalization.npy").astype(np.float64)
    v1_threshold = json.loads((ROOT / "outputs/capstone_experiment_v1/training_receipt.json").read_text())["dnabert_artifact"]["selected"]["threshold"]

    def cal_from(path):
        c = json.loads(Path(path).read_text())
        return Calibrator(c["method"], c["slope"], c["intercept"], c.get("temperature")), float(c["operating_threshold"])

    cal_t, thr_t = cal_from(ROOT / "outputs/v2_release/calibrator.json")
    cal_f, thr_f = cal_from(ROOT / "outputs/v2_heads/base_w64_mean/calibrator.json")
    st = torch.load(ROOT / "outputs/v2_lora_A/epoch_2.pt", map_location="cpu")["head"]
    wj, bj = st["linear.weight"].numpy().astype(np.float64).reshape(-1), float(st["linear.bias"])
    mj, sj = st["mean"].numpy().astype(np.float64), st["scale"].numpy().astype(np.float64)
    hf = np.load(ROOT / "outputs/v2_heads/base_w64_mean/primary_head.npz")
    wf, bf, mf, sf = hf["weight"].astype(np.float64), float(hf["bias"]), hf["mean"].astype(np.float64), hf["scale"].astype(np.float64)

    result, rng = {}, np.random.default_rng(20261110)
    for name, rows in SETS.items():
        y = np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows])
        groups = np.array([r["group_id"] for r in rows])
        x1 = np.stack([np.load(CACHE / f"{r['accession']}.npy") for r in rows]).astype(np.float64)
        l1 = ((x1 - norm[0]) / norm[1]) @ head[:-1] + head[-1]
        lt = ((np.stack([np.load(ROOT / f"data/features/v2/merged_A/{r['accession']}.npy").mean(0) for r in rows]).astype(np.float64) - mj) / sj) @ wj + bj
        lf = ((np.stack([np.load(ROOT / f"data/features/v2/base/{r['accession']}.npy").mean(0) for r in rows]).astype(np.float64) - mf) / sf) @ wf + bf
        scores = {"v1": (l1, sigmoid(l1), v1_threshold), "v2 frozen": (lf, cal_f.apply_logits(lf), thr_f),
                  "v2 tuned": (lt, cal_t.apply_logits(lt), thr_t)}
        ug = np.unique(groups)
        idx = {g: np.flatnonzero(groups == g) for g in ug}
        boots = {k: [] for k in scores}
        for _ in range(500):
            pick = np.concatenate([idx[g] for g in rng.choice(ug, ug.size, replace=True)])
            if y[pick].min() == y[pick].max():
                continue
            for k, (lg, _, _) in scores.items():
                boots[k].append(auroc(y[pick], lg[pick]))
        entry = {"n": len(rows), "positives": int(y.sum()), "negatives": int((1 - y).sum()), "models": {}}
        for k, (lg, pr, thr) in scores.items():
            m = score_metrics(y, pr, thr)
            entry["models"][k] = {"auroc": auroc(y, lg), "auroc_ci95": [float(np.quantile(boots[k], .025)), float(np.quantile(boots[k], .975))],
                                  "accuracy": m["accuracy"], "sensitivity": m["recall"], "specificity": m["specificity"],
                                  "macro_f1": m["macro_f1"], "mcc": m["mcc"], "threshold": thr}
        diff = np.array(boots["v2 tuned"]) - np.array(boots["v1"])
        entry["v2_tuned_minus_v1_auroc"] = {"point": entry["models"]["v2 tuned"]["auroc"] - entry["models"]["v1"]["auroc"],
                                            "ci95": [float(np.quantile(diff, .025)), float(np.quantile(diff, .975))],
                                            "bootstrap_share_v2_better": float((diff > 0).mean())}
        result[name] = entry
    (ROOT / "outputs/v2_v1_dev_head_to_head.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    md = ["# v1 vs v2 on the same development genomes (genomes v1 never saw)", "",
          "v1 uses its own 16-window features, normalization, head and 0.6 threshold (uncalibrated). v2 uses 64 windows with its "
          "calibrated operating threshold. AUROC intervals are 95% biological-group bootstrap. The sealed holdout is not used.", ""]
    for name, e in result.items():
        md += [f"## {name} (n={e['n']}, pathogenic {e['positives']}, non-pathogenic {e['negatives']})", "",
               "| Model | AUROC [95% CI] | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC |", "|---|---|---|---|---|---|---|"]
        for k, m in e["models"].items():
            md.append(f"| {k} | {m['auroc']:.3f} [{m['auroc_ci95'][0]:.3f}, {m['auroc_ci95'][1]:.3f}] | {m['accuracy']:.3f} | "
                      f"{m['sensitivity']:.3f} | {m['specificity']:.3f} | {m['macro_f1']:.3f} | {m['mcc']:.3f} |")
        dd = e["v2_tuned_minus_v1_auroc"]
        md += ["", f"v2 tuned minus v1 AUROC: {dd['point']:+.3f} (95% CI {dd['ci95'][0]:+.3f} to {dd['ci95'][1]:+.3f}); "
                   f"v2 better in {dd['bootstrap_share_v2_better']:.0%} of bootstrap resamples.", ""]
    (ROOT / "MODEL_COMPARISON_V1_VS_V2_DEV.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
