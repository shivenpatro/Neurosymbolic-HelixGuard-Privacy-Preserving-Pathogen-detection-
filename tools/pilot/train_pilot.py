"""Exploratory pilot head for viruses or fungi on frozen DNABERT-S embeddings.

Nothing here touches the bacterial v1/v2 releases: the encoder is loaded read-only, outputs go to
outputs/<domain>_pilot/ and data/reports/pilot/, and the result is labelled EXPLORATORY_NOT_FOR_APP.

Evaluation (no separate holdout is possible at this size):
  * leave-one-group-out cross-validation, group = virus family or fungal genus ("unseen clade")
  * repeated stratified 5-fold cross-validation ("clade may be seen")
  * label-permutation null for the grouped analysis
  * a 4-mer composition baseline and a GC-content-only baseline

Run:  python tools/pilot/train_pilot.py --domain virus|fungi
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.training import dnabert_v2 as d  # noqa: E402

SEED = 20261112
BANK = 64
MIN_WINDOWS = 1
EMBED_FLOOR = 1000      # embed everything with at least this many clean bases; --min-bases filters afterwards
DEFAULT_MIN_BASES = 2000  # fixed in advance for coverage reasons (one full window); not chosen by performance


def read_plain_fasta(path: Path) -> list[str]:
    contigs, parts = [], []
    for raw in path.read_text(encoding="ascii", errors="ignore").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(">"):
            if parts:
                contigs.append("".join(parts).upper().replace("U", "T"))
            parts = []
        else:
            parts.append(line)
    if parts:
        contigs.append("".join(parts).upper().replace("U", "T"))
    return contigs


def kmer_features(windows: list[str], k: int = 4) -> np.ndarray:
    table = np.zeros(256, dtype=np.int64)
    for base, code in ((b"A", 0), (b"C", 1), (b"G", 2), (b"T", 3)):
        table[base[0]] = code
    counts = np.zeros(4 ** k)
    for window in windows:
        codes = table[np.frombuffer(window.encode("ascii"), dtype=np.uint8)]
        if len(codes) < k:
            continue
        index = np.zeros(len(codes) - k + 1, dtype=np.int64)
        for j in range(k):
            index = index * 4 + codes[j:len(codes) - k + 1 + j]
        counts += np.bincount(index, minlength=4 ** k)
    return counts / max(counts.sum(), 1)


def load_manifest(domain: str):
    if domain == "virus":
        path = ROOT / "data/manifests/pilot/virus_pilot_manifest.csv"
        rows = list(csv.DictReader(path.open(encoding="utf-8")))
        items = [{"id": r["virus_tax_id"], "name": r["name"], "group": r["family"], "label": int(r["label"]),
                  "kind": r["kind"], "fasta": ROOT / f".cache/pilot/virus_fasta/{r['virus_tax_id']}.fna"} for r in rows]
    else:
        path = ROOT / "data/manifests/pilot/fungi_pilot_manifest.csv"
        rows = list(csv.DictReader(path.open(encoding="utf-8")))
        items = [{"id": r["species"].replace(" ", "_"), "name": r["species"], "group": r["genus"], "label": int(r["label"]),
                  "kind": "human" if r["label"] == "1" else "negative",
                  "fasta": ROOT / f".cache/pilot/fungi_fasta/{r['species'].replace(' ', '_')}.fna"} for r in rows]
    return path, [i for i in items if i["fasta"].exists()], len(rows)


def embed(items, domain):
    cache = ROOT / f".cache/pilot/emb_{domain}.npz"
    if cache.exists():
        z = np.load(cache, allow_pickle=True)
        clean_all = z["clean"] if "clean" in z.files else np.full(len(z["ids"]), 10 ** 9)
        have = {k: (z["emb"][i], z["kmer"][i], z["gc"][i], int(clean_all[i])) for i, k in enumerate(z["ids"])}
    else:
        have = {}
    todo = [i for i in items if i["id"] not in have]
    if todo:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"encoder device: {device}" + (f" ({torch.cuda.get_device_name(0)})" if device == "cuda" else ""), flush=True)
        tokenizer, model = d.load_encoder(device)
        model.eval()
        for n, item in enumerate(todo, 1):
            contigs = read_plain_fasta(item["fasta"])
            clean = sum(len(m.group(0)) for c in contigs for m in d.DNA_RUN.finditer(c))
            if clean < EMBED_FLOOR:
                continue
            windows = d.select_bank(contigs, BANK)
            if len(windows) < MIN_WINDOWS:
                continue
            vectors = []
            with torch.no_grad():
                for start in range(0, len(windows), 16):
                    encoded = d.tokenize(tokenizer, windows[start:start + 16], device)
                    vectors.append(d.pooled_embeddings(model, encoded).float().cpu().numpy())
            emb = np.concatenate(vectors).mean(axis=0)
            gc = np.mean([(w.count("G") + w.count("C")) / len(w) for w in windows])
            have[item["id"]] = (emb, kmer_features(windows), np.array([gc]), int(clean))
            if n % 20 == 0:
                print(f"embedded {n}/{len(todo)}", flush=True)
        ids = list(have)
        np.savez(cache, ids=np.array(ids), emb=np.stack([have[i][0] for i in ids]),
                 kmer=np.stack([have[i][1] for i in ids]), gc=np.stack([have[i][2] for i in ids]),
                 clean=np.array([have[i][3] for i in ids]))
    kept = [i for i in items if i["id"] in have]
    return (kept, np.stack([have[i["id"]][0] for i in kept]), np.stack([have[i["id"]][1] for i in kept]),
            np.stack([have[i["id"]][2] for i in kept]), np.array([have[i["id"]][3] for i in kept]))


LAMBDA = 1.0  # fixed in advance; no tuning on this small set


def standardise(Xtr, Xte):
    mean, scale = Xtr.mean(axis=0), Xtr.std(axis=0)
    scale = np.where(scale < 1e-8, 1.0, scale)
    return (Xtr - mean) / scale, (Xte - mean) / scale, mean, scale


def fit_scores(Xtr, ytr, Xte):
    """Class-balanced ridge classifier in dual form (linear kernel + bias). Scores >= 0 mean positive."""
    A, B, _, _ = standardise(Xtr, Xte)
    dim = A.shape[1]
    K = A @ A.T / dim + 1.0
    t = np.where(ytr == 1, 1.0, -1.0)
    n_pos, n_neg = max(int(ytr.sum()), 1), max(int((1 - ytr).sum()), 1)
    w = np.where(ytr == 1, len(ytr) / (2 * n_pos), len(ytr) / (2 * n_neg))
    alpha = np.linalg.solve(K + np.diag(LAMBDA / w), t)
    return (B @ A.T / dim + 1.0) @ alpha


def fit_primal(X, y):
    """Primal weights of the same classifier, for saving the head."""
    A, _, mean, scale = standardise(X, X[:1])
    dim = A.shape[1]
    K = A @ A.T / dim + 1.0
    t = np.where(y == 1, 1.0, -1.0)
    n_pos, n_neg = max(int(y.sum()), 1), max(int((1 - y).sum()), 1)
    w = np.where(y == 1, len(y) / (2 * n_pos), len(y) / (2 * n_neg))
    alpha = np.linalg.solve(K + np.diag(LAMBDA / w), t)
    return mean, scale, (A.T @ alpha) / dim, float(alpha.sum())


def auroc(y, s):
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty(len(s))
    sorted_s = s[order]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and sorted_s[j + 1] == sorted_s[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    n_pos, n_neg = int(y.sum()), int((1 - y).sum())
    return float((ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def auprc(y, s):
    order = np.argsort(-s, kind="mergesort")
    hits = y[order]
    precision = np.cumsum(hits) / np.arange(1, len(hits) + 1)
    return float((precision * hits).sum() / max(hits.sum(), 1))


def grouped_oof(X, y, groups):
    score = np.zeros(len(y))
    for g in np.unique(groups):
        te = groups == g
        tr = ~te
        if len(set(y[tr])) < 2:
            continue
        score[te] = fit_scores(X[tr], y[tr], X[te])
    return score


def repeated_oof(X, y, repeats=3):
    scores = []
    for r in range(repeats):
        rng = np.random.default_rng(SEED + r)
        fold = np.zeros(len(y), dtype=int)
        for label in (0, 1):
            idx = rng.permutation(np.where(y == label)[0])
            fold[idx] = np.arange(len(idx)) % 5
        score = np.zeros(len(y))
        for k in range(5):
            te = fold == k
            score[te] = fit_scores(X[~te], y[~te], X[te])
        scores.append(score)
    return np.mean(scores, axis=0)


def metrics(y, s, threshold=0.0):
    pred = (s >= threshold).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    fp = int(((pred == 1) & (y == 0)).sum()); fn = int(((pred == 0) & (y == 1)).sum())
    sens, spec = tp / max(tp + fn, 1), tn / max(tn + fp, 1)
    prec_pos, prec_neg = tp / max(tp + fp, 1), tn / max(tn + fn, 1)
    f1_pos = 2 * prec_pos * sens / max(prec_pos + sens, 1e-12)
    f1_neg = 2 * prec_neg * spec / max(prec_neg + spec, 1e-12)
    denom = np.sqrt(float(tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = (tp * tn - fp * fn) / denom if denom else 0.0
    return {"n": int(len(y)), "positives": int(y.sum()), "auroc": auroc(y, s), "auprc": auprc(y, s),
            "sensitivity": sens, "specificity": spec, "macro_f1": (f1_pos + f1_neg) / 2, "mcc": float(mcc)}


def group_bootstrap_auc(y, p, groups, n=500):
    rng = np.random.default_rng(SEED)
    unique = np.unique(groups)
    members = {g: np.where(groups == g)[0] for g in unique}
    values = []
    for _ in range(n):
        picked = rng.choice(unique, size=len(unique), replace=True)
        idx = np.concatenate([members[g] for g in picked])
        if len(set(y[idx])) == 2:
            values.append(auroc(y[idx], p[idx]))
    return [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]


def permutation_null(X, y, groups, runs=20):
    rng = np.random.default_rng(SEED)
    out = []
    for _ in range(runs):
        # Permute the class labels across whole groups so the group structure is preserved.
        assignment = {g: rng.integers(0, 2) for g in np.unique(groups)}
        shuffled = np.array([assignment[g] for g in groups])
        if len(set(shuffled)) < 2:
            continue
        out.append(auroc(shuffled, grouped_oof(X, shuffled, groups)))
    return {"mean": float(np.mean(out)), "p95": float(np.percentile(out, 95)), "runs": len(out)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", choices=["virus", "fungi"], required=True)
    ap.add_argument("--min-bases", type=int, default=DEFAULT_MIN_BASES, help="minimum clean bases per genome")
    ap.add_argument("--tag", default="", help="non-empty tag marks a sensitivity run: separate files, no head saved")
    args = ap.parse_args()
    domain, tag = args.domain, args.tag
    suffix = f"_{tag}" if tag else ""
    manifest_path, items, requested = load_manifest(domain)
    print(f"{domain}: {len(items)} genomes on disk of {requested} requested; min clean bases {args.min_bases}", flush=True)
    items, X, K, GC, CLEAN = embed(items, domain)
    keep = CLEAN >= args.min_bases
    items = [i for i, k in zip(items, keep) if k]
    X, K, GC = X[keep], K[keep], GC[keep]
    y = np.array([i["label"] for i in items])
    groups = np.array([i["group"] for i in items])
    kinds = np.array([i["kind"] for i in items])
    print(f"{domain}: embedded {len(items)}; positives {int(y.sum())}; groups {len(set(groups))}", flush=True)

    feature_sets = {"dnabert_s": X, "kmer4_baseline": K, "gc_only_baseline": GC}
    results = {"domain": domain, "status": "EXPLORATORY_NOT_FOR_APP", "min_clean_bases": args.min_bases,
               "run_kind": "sensitivity" if tag else "primary (threshold fixed in advance)",
               "genomes": int(len(y)), "positives": int(y.sum()),
               "negatives": int((1 - y).sum()), "groups": int(len(set(groups))), "requested": requested,
               "label_manifest": str(manifest_path.relative_to(ROOT)),
               "label_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(), "evaluations": {}}
    subsets = {"all": np.ones(len(y), bool)}
    if domain == "virus":
        subsets["human_vs_hard_negatives(vertebrate hosts)"] = (kinds == "human") | (kinds == "hard_negative")
        subsets["human_vs_easy_negatives(non-vertebrate hosts)"] = (kinds == "human") | (kinds == "easy_negative")
    for name, features in feature_sets.items():
        grouped = grouped_oof(features, y, groups)
        repeated = repeated_oof(features, y)
        block = {}
        for subset, mask in subsets.items():
            if len(set(y[mask])) < 2:
                continue
            block[subset] = {
                "unseen_group": {**metrics(y[mask], grouped[mask]),
                                 "auroc_ci95_group_bootstrap": group_bootstrap_auc(y[mask], grouped[mask], groups[mask])},
                "random_folds": {**metrics(y[mask], repeated[mask]),
                                 "auroc_ci95_group_bootstrap": group_bootstrap_auc(y[mask], repeated[mask], groups[mask])},
            }
        results["evaluations"][name] = block
        print(name, "done", flush=True)
    results["permutation_null_unseen_group_auroc"] = permutation_null(X, y, groups)

    # Final head on all labelled genomes (for the record; not wired into the app).
    out_dir = ROOT / f"outputs/{domain}_pilot"
    if not tag:
        mean, scale, coef, intercept = fit_primal(X, y)
        out_dir.mkdir(parents=True, exist_ok=True)
        np.savez(out_dir / "head.npz", mean=mean, scale=scale, coef=coef, intercept=np.array([intercept]))
        head_hash = hashlib.sha256((out_dir / "head.npz").read_bytes()).hexdigest()
        (out_dir / "pilot_manifest.json").write_text(json.dumps({
            "status": "EXPLORATORY_NOT_FOR_APP", "domain": domain, "encoder": "frozen DNABERT-S (no LoRA adapter)",
            "min_clean_bases": args.min_bases,
            "encoder_revision": d.ENCODER_REVISION, "head": "class-balanced ridge linear classifier, lambda=%s, scores >= 0 are positive" % LAMBDA,
            "head_sha256": head_hash, "genomes": int(len(y)), "seed": SEED, "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "note": "Not integrated in the application, router or any release. Metrics are cross-validated estimates on a small weak-label set."
        }, indent=2), encoding="utf-8")
    report_dir = ROOT / "data/reports/pilot"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / f"{domain}_pilot_results{suffix}.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    def row(label, m):
        lo, hi = m["auroc_ci95_group_bootstrap"]
        return f"| {label} | {m['n']} | {m['auroc']:.3f} [{lo:.3f}, {hi:.3f}] | {m['sensitivity']:.2f} | {m['specificity']:.2f} | {m['macro_f1']:.2f} | {m['mcc']:.2f} |"
    lines = [f"# {domain} pilot results (EXPLORATORY, not part of the app or any release)", "",
             f"{len(y)} genomes ({int(y.sum())} positive / {int((1 - y).sum())} negative), {len(set(groups))} groups. "
             f"Frozen DNABERT-S, mean-pooled over up to {BANK} windows, class-balanced ridge linear head (decision threshold 0). Cross-validated; no sealed holdout.", ""]
    for name, block in results["evaluations"].items():
        lines += [f"## {name}", "", "| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |", "|---|---|---|---|---|---|---|"]
        for subset, modes in block.items():
            lines.append(row(f"{subset}, unseen {'family' if domain == 'virus' else 'genus'}", modes["unseen_group"]))
            lines.append(row(f"{subset}, random folds", modes["random_folds"]))
        lines.append("")
    null = results["permutation_null_unseen_group_auroc"]
    lines += [f"Label-permutation null (unseen-group AUROC with labels shuffled across groups): mean {null['mean']:.3f}, 95th percentile {null['p95']:.3f}, {null['runs']} runs."]
    lines.insert(2, f"Minimum clean bases per genome: {args.min_bases} ({results['run_kind']}).")
    (report_dir / f"{domain}_pilot_results{suffix}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:30]), flush=True)


if __name__ == "__main__":
    main()
