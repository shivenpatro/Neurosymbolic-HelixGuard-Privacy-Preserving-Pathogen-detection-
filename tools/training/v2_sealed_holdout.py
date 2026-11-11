#!/usr/bin/env python3
"""ONE-TIME v1 vs v2 evaluation on the sealed promotion cohort (protocol v2, section 8).

Guards: sealed manifest hash must match its receipt; release artifacts must match the release manifest; refuses to run
if a result file already exists.  No model, threshold, calibrator or policy is changed here.  All numbers are written
as-is, including a NOT-PROMOTED outcome.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import torch  # noqa: E402

from helixguard.analysis import assessment_v2 as asm  # noqa: E402
from helixguard.training import dnabert_v2 as d  # noqa: E402
from helixguard.training.calibration import Calibrator, sigmoid  # noqa: E402
from helixguard.training.logistic import metrics as score_metrics  # noqa: E402
from helixguard.training.lora import inject_lora, load_lora_state, merge_lora  # noqa: E402
from helixguard.privacy import ckks_bundle_v2 as b2  # noqa: E402

V2 = ROOT / "data/manifests/v2"
RELEASE = ROOT / "outputs/v2_release"
RESULT = ROOT / "outputs/v2_holdout_RESULT.json"
REPORT = ROOT / "MODEL_COMPARISON_HOLDOUT_V2.md"
CACHE = ROOT / ".cache/v2/holdout"
CONFIG = json.loads((ROOT / "configs/capstone_training_v2.json").read_text(encoding="utf-8"))
GATE = CONFIG["promotion_gate"]

spec = importlib.util.spec_from_file_location("v1fb", ROOT / "tools/data/build_feature_bundles.py")
v1fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v1fb)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preflight() -> list[dict]:
    if RESULT.exists():
        raise SystemExit("STOP: holdout already evaluated (overwrite-protected)")
    seal = json.loads((V2 / "bacterial_v2_promotion_cohort_SEALED_receipt.json").read_text())
    if sha(V2 / "bacterial_v2_promotion_cohort_SEALED.csv") != seal["manifest_sha256"]:
        raise SystemExit("STOP: sealed manifest changed after sealing")
    manifest = json.loads((RELEASE / "release_manifest.json").read_text())
    for name, expected in manifest["artifact_sha256"].items():
        if name != "release_manifest.json" and sha(RELEASE / name) != expected:
            raise SystemExit(f"STOP: release artifact changed: {name}")
    for needed in ("selective_policy_exploratory15.json", "familiarity_index.npz"):
        if not (RELEASE / needed).is_file():
            raise SystemExit(f"STOP: release incomplete: {needed}")
    return list(csv.DictReader(open(V2 / "bacterial_v2_promotion_cohort_SEALED.csv", encoding="utf-8")))


def auroc(y, s):
    r = rankdata(s)
    n1, n0 = y.sum(), (1 - y).sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def embed_all(rows: list[dict]) -> dict[str, dict[str, np.ndarray]]:
    """v1 (16 windows, v1 method), v2a frozen (64 windows), v2 tuned (64 windows, adapter merged); fp32 deterministic."""
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE / "embeddings.npz"
    if cache_file.is_file():
        z = np.load(cache_file, allow_pickle=True)
        return {"v1": z["v1"].item(), "v2a": z["v2a"].item(), "v2": z["v2"].item()}
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    out = {"v1": {}, "v2a": {}, "v2": {}}
    tokenizer, model = d.load_encoder("cuda")
    model.eval()
    contigs = {r["accession"]: d.fasta_contigs(ROOT / r["local_path"]) for r in rows}

    def pool(model_, seqs, batch):
        parts = []
        for off in range(0, len(seqs), batch):
            enc = d.tokenize(tokenizer, seqs[off:off + batch])
            with torch.no_grad():
                parts.append(d.pooled_embeddings(model_, enc).float().cpu().numpy())
        return np.concatenate(parts)

    for r in rows:   # frozen: v2a (64 windows) and v1 (16 windows, v1 selection and token-budget rule)
        a = r["accession"]
        out["v2a"][a] = pool(model, d.select_bank(contigs[a]), 32).mean(axis=0)
        w1 = [v1fb._fit_token_budget(w, tokenizer) for w in v1fb.candidate_windows(contigs[a], count=16, target_bases=2000)]
        parts = []
        for off in range(0, len(w1), 8):
            enc = tokenizer(w1[off:off + 8], padding=True, truncation=False, return_special_tokens_mask=True, return_tensors="pt")
            enc = {k: v.to("cuda") for k, v in enc.items()}
            with torch.no_grad():
                hid = model(input_ids=enc["input_ids"], attention_mask=enc["attention_mask"])[0]
                keep = enc["attention_mask"].bool() & ~enc["special_tokens_mask"].bool()
                parts.append(((hid * keep.unsqueeze(-1)).sum(1) / keep.sum(1, keepdim=True)).cpu().numpy())
        out["v1"][a] = np.concatenate(parts).astype(np.float32).mean(axis=0, dtype=np.float64).astype(np.float32)
    spec_a = CONFIG["variants"]["A"]
    inject_lora(model, targets=tuple(spec_a["targets"]), rank=spec_a["rank"], alpha=spec_a["alpha"], dropout=0.0, layers=12)
    load_lora_state(model, torch.load(RELEASE / "adapter.pt", map_location="cpu"))
    merge_lora(model)
    model.eval()
    for r in rows:
        a = r["accession"]
        out["v2"][a] = pool(model, d.select_bank(contigs[a]), 32).mean(axis=0)
    np.savez(cache_file, v1=np.array(out["v1"], dtype=object), v2a=np.array(out["v2a"], dtype=object), v2=np.array(out["v2"], dtype=object))
    return out


def main() -> int:
    rows = preflight()
    started = time.time()
    y = np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows])
    groups = np.array([r["group_id"] for r in rows])
    emb = embed_all(rows)
    acc = [r["accession"] for r in rows]

    # ---- logits ---------------------------------------------------------------------------------------
    h1 = np.load(ROOT / "outputs/capstone_experiment_v1/dnabert_s_logistic_weights.npy").astype(np.float64)
    n1 = np.load(ROOT / "outputs/capstone_experiment_v1/dnabert_s_logistic_normalization.npy").astype(np.float64)
    v1_thr = json.loads((ROOT / "outputs/capstone_experiment_v1/training_receipt.json").read_text())["dnabert_artifact"]["selected"]["threshold"]
    l1 = ((np.stack([emb["v1"][a] for a in acc]).astype(np.float64) - n1[0]) / n1[1]) @ h1[:-1] + h1[-1]
    ha = np.load(ROOT / "outputs/v2_heads/base_w64_mean/primary_head.npz")
    la = ((np.stack([emb["v2a"][a] for a in acc]).astype(np.float64) - ha["mean"]) / ha["scale"]) @ ha["weight"].astype(np.float64) + float(ha["bias"])
    hp, hb = np.load(RELEASE / "primary_head.npz"), np.load(RELEASE / "bootstrap_heads.npz")
    xt = (np.stack([emb["v2"][a] for a in acc]).astype(np.float64) - hp["mean"].astype(np.float64)) / hp["scale"].astype(np.float64)
    lt = xt @ hp["weight"].astype(np.float64) + float(hp["bias"])
    bl = xt @ hb["weights"].astype(np.float64).T + hb["biases"].astype(np.float64)

    def cal_of(path):
        c = json.loads(Path(path).read_text())
        return Calibrator(c["method"], c["slope"], c["intercept"], c.get("temperature")), float(c["operating_threshold"])

    cal_t, thr_t = cal_of(RELEASE / "calibrator.json")
    cal_a, thr_a = cal_of(ROOT / "outputs/v2_heads/base_w64_mean/calibrator.json")
    models = {"v1": (l1, sigmoid(l1), v1_thr), "v2a": (la, cal_a.apply_logits(la), thr_a), "v2": (lt, cal_t.apply_logits(lt), thr_t)}

    # ---- subsets -----------------------------------------------------------------------------------------
    ani = np.array([float(r["nearest_dev_ani"]) if r["nearest_dev_ani"] else 0.0 for r in rows])
    subsets = {"all_200": np.ones(len(rows), bool), "novel_ani_lt_0.95": ani < 0.95, "close_ani_ge_0.98": ani >= 0.98}

    def block(mask):
        yy = y[mask]
        res = {"n": int(mask.sum()), "pos": int(yy.sum()), "neg": int((1 - yy).sum()), "models": {}}
        for name, (lg, pr, thr) in models.items():
            m = score_metrics(yy, pr[mask], thr)
            res["models"][name] = {"auroc": auroc(yy, lg[mask]), "auprc": m["auprc"], "accuracy": m["accuracy"], "sensitivity": m["recall"],
                                   "specificity": m["specificity"], "macro_f1": m["macro_f1"], "mcc": m["mcc"], "brier": m["brier_score"],
                                   "ece10": m["ece_10_bin"], "threshold": thr, "confusion": m["confusion_matrix"]}
        return res

    results = {k: block(m) for k, m in subsets.items()}

    # ---- paired group bootstrap (5000) -------------------------------------------------------------------
    rng = np.random.default_rng(20261110)
    ug = np.unique(groups)
    idx = {g: np.flatnonzero(groups == g) for g in ug}
    diffs, aur = [], {"v1": [], "v2": [], "v2a": []}
    for _ in range(GATE["bootstrap_replicates"]):
        pick = np.concatenate([idx[g] for g in rng.choice(ug, ug.size, replace=True)])
        yy = y[pick]
        if yy.min() == yy.max():
            continue
        f = {n: score_metrics(yy, pr[pick], thr)["macro_f1"] for n, (lg, pr, thr) in models.items()}
        diffs.append(f["v2"] - f["v1"])
        for n, (lg, _, _) in models.items():
            aur[n].append(auroc(yy, lg[pick]))
    diffs = np.array(diffs)
    boot = {"p_v2_macro_f1_better_than_v1": float((diffs > 0).mean()), "macro_f1_diff_ci95": [float(np.quantile(diffs, .025)), float(np.quantile(diffs, .975))],
            "auroc_ci95": {n: [float(np.quantile(v, .025)), float(np.quantile(v, .975))] for n, v in aur.items()}}

    # ---- CKKS on every holdout genome ----------------------------------------------------------------------
    ck = []
    for i, a in enumerate(acc):
        res = b2.score_through_server(emb["v2"][a], RELEASE, bundle_version="helixguard-v2-head-bundle-1")
        ck.append({"max_err": res["max_abs_logit_error"], "agree": res["decision_agreement_all_heads"], "secret": res["server_secret_key_present"],
                   "primary_matches": abs(res["decrypted_logits"][0] - float(lt[i])) < 1e-3})
    ckks = {"records": len(ck), "max_abs_logit_error": max(c["max_err"] for c in ck), "decision_agreement_all": all(c["agree"] for c in ck),
            "primary_logit_matches_plaintext": all(c["primary_matches"] for c in ck), "server_secret_key_present": any(c["secret"] for c in ck)}

    # ---- tiers and familiarity on the holdout ------------------------------------------------------------------
    policy = json.loads((RELEASE / "selective_policy_exploratory15.json").read_text())
    index = np.load(RELEASE / "familiarity_index.npz")
    sk = ROOT / ".cache/v2/sketches"
    tier_rows = []
    boot_p = cal_t.apply_logits(bl.reshape(-1)).reshape(bl.shape)
    dis = boot_p.std(axis=1, ddof=1)
    pt = models["v2"][1]
    for i, a in enumerate(acc):
        q = np.load(sk / f"{a}.npy")
        pos = np.searchsorted(index["hashes"], q)
        pos[pos >= index["hashes"].size] = index["hashes"].size - 1
        hit = index["hashes"][pos] == q
        cont = 0.0
        if hit.any():
            shared = np.bincount(index["owner"][pos[hit]], minlength=index["sizes"].size)
            cont = float((shared / np.minimum(index["sizes"], q.size)).max())
        band = asm.familiarity_band(min(cont, 1.0))
        tier_rows.append({"band": band, "tier": asm.confidence_tier(float(pt[i]), float(dis[i]), policy, band)["tier"],
                          "verdict": asm.verdict(float(pt[i]), policy), "correct_at_op": int((pt[i] >= thr_t) == bool(y[i]))})
    by_band, by_tier = {}, {}
    for key, store in (("band", by_band), ("tier", by_tier)):
        for t in sorted({r[key] for r in tier_rows}):
            sel = [r for r in tier_rows if r[key] == t]
            store[t] = {"n": len(sel), "accuracy_at_operating_threshold": float(np.mean([r["correct_at_op"] for r in sel]))}

    # ---- gates (pre-declared) ---------------------------------------------------------------------------------------
    A, M1, M2 = results["all_200"], results["all_200"]["models"]["v1"], results["all_200"]["models"]["v2"]
    raw_brier = score_metrics(y, sigmoid(lt), 0.5)["brier_score"]
    raw_ece = score_metrics(y, sigmoid(lt), 0.5)["ece_10_bin"]
    novel = results["novel_ani_lt_0.95"]["models"]
    must = {
        "paired_p_macro_f1_improves_ge_0.90": boot["p_v2_macro_f1_better_than_v1"] >= GATE["must_pass"]["paired_group_bootstrap_probability_macro_f1_improves_minimum"],
        "macro_f1_gain_ge_0.03": M2["macro_f1"] - M1["macro_f1"] >= GATE["must_pass"]["macro_f1_gain_minimum"],
        "mcc_gain_ge_0.03": M2["mcc"] - M1["mcc"] >= GATE["must_pass"]["mcc_gain_minimum"],
        "specificity_ge_v1_and_ge_0.60": M2["specificity"] >= M1["specificity"] and M2["specificity"] >= GATE["must_pass"]["specificity_at_least_v1_and_minimum"],
        "ckks_agreement_100pct_and_error_lt_1e-3": ckks["decision_agreement_all"] and ckks["max_abs_logit_error"] < GATE["must_pass"]["ckks_max_abs_logit_error"],
    }
    guard = {
        "sensitivity_loss_le_0.05": M1["sensitivity"] - M2["sensitivity"] <= GATE["guard_rails"]["sensitivity_loss_maximum"],
        "auroc_loss_le_0.02": M1["auroc"] - M2["auroc"] <= GATE["guard_rails"]["auroc_loss_maximum"],
        "calibrated_brier_not_worse_than_raw": M2["brier"] <= raw_brier,
        "calibrated_ece_le_0.12_and_not_worse_than_raw": M2["ece10"] <= GATE["guard_rails"]["calibrated_ece_maximum"] and M2["ece10"] <= raw_ece,
        "novel_subset_macro_f1_not_worse_than_v1": novel["v2"]["macro_f1"] >= novel["v1"]["macro_f1"],
    }
    promoted = all(must.values()) and all(guard.values())
    out = {
        "schema_version": "helixguard-v2-holdout-result-v1", "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "seconds": time.time() - started, "sealed_manifest_sha256": json.loads((V2 / "bacterial_v2_promotion_cohort_SEALED_receipt.json").read_text())["manifest_sha256"],
        "release_manifest_sha256": sha(RELEASE / "release_manifest.json"), "config_sha256": sha(ROOT / "configs/capstone_training_v2.json"),
        "results": results, "bootstrap": boot, "ckks": ckks, "must_pass": must, "guard_rails": guard,
        "decision": "PROMOTED" if promoted else "NOT_PROMOTED_V1_REMAINS_ACTIVE",
        "tier_and_familiarity_on_holdout": {"by_band": by_band, "by_tier": by_tier},
        "raw_vs_calibrated": {"brier_raw": raw_brier, "brier_calibrated": M2["brier"], "ece_raw": raw_ece, "ece_calibrated": M2["ece10"]},
        "tuning_after_result": False,
    }
    RESULT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    md = ["# Sealed holdout: v1 vs v2 (one-time evaluation)", "", f"Decision: **{out['decision']}**", "",
          "Sealed list hash matched its receipt; release artifacts matched the release manifest; nothing was tuned after seeing results. "
          "v1 uses its own 16-window features, head and 0.6 threshold; v2a/v2 use 64 windows and their calibrated operating thresholds.", ""]
    for name, res in results.items():
        md += [f"## {name} (n={res['n']}, pathogenic {res['pos']}, non-pathogenic {res['neg']})", "",
               "| Model | AUROC | AUPRC | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC | Brier | ECE |", "|---|---|---|---|---|---|---|---|---|---|"]
        for mn, m in res["models"].items():
            md.append(f"| {mn} | {m['auroc']:.3f} | {m['auprc']:.3f} | {m['accuracy']:.3f} | {m['sensitivity']:.3f} | {m['specificity']:.3f} | "
                      f"{m['macro_f1']:.3f} | {m['mcc']:.3f} | {m['brier']:.3f} | {m['ece10']:.3f} |")
        md.append("")
    md += ["## Gates", "", "| Gate | Passed |", "|---|---|"] + [f"| must: {k} | {v} |" for k, v in must.items()] + [f"| guard: {k} | {v} |" for k, v in guard.items()]
    md += ["", f"Paired group bootstrap: P(v2 macro-F1 > v1) = {boot['p_v2_macro_f1_better_than_v1']:.2f}; macro-F1 difference 95% CI "
               f"[{boot['macro_f1_diff_ci95'][0]:+.3f}, {boot['macro_f1_diff_ci95'][1]:+.3f}].", "",
           f"CKKS: {ckks['records']} genomes, max |logit error| {ckks['max_abs_logit_error']:.2e}, all 21-head decisions agree: {ckks['decision_agreement_all']}, server secret key present: {ckks['server_secret_key_present']}.", "",
           "## Accuracy by familiarity band and confidence tier (v2, operating threshold)", "", "| Group | n | Accuracy |", "|---|---|---|"]
    md += [f"| band {k} | {v['n']} | {v['accuracy_at_operating_threshold']:.3f} |" for k, v in by_band.items()]
    md += [f"| tier {k} | {v['n']} | {v['accuracy_at_operating_threshold']:.3f} |" for k, v in by_tier.items()]
    REPORT.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(out["decision"], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
