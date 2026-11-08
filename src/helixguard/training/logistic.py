"""Deterministic regularized logistic fitting over precomputed feature vectors.

The module does not read sequence data or load DNABERT-S.  A caller supplies a
frozen matrix of record-level representations and explicit train/validation
roles.  Sealed-test observations are rejected by the surrounding runner.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import torch


CONFIG_VERSION = "helixguard-linear-training-config-v1"
ALLOWED_SELECTION_METRICS = {"macro_f1", "auroc", "auprc", "mcc", "accuracy"}


class TrainingError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise TrainingError(message)


def validate_config(config: dict[str, Any], *, real_run: bool) -> None:
    fields = {
        "schema_version", "experiment_id", "seed", "optimizer", "learning_rate",
        "max_iterations", "l2_candidates", "threshold_candidates", "class_weight",
        "selection_metric", "standardize", "bootstrap_samples", "confidence_level",
        "device",
    }
    missing = sorted(fields - set(config))
    unknown = sorted(set(config) - fields)
    require(not missing, f"training configuration missing fields: {', '.join(missing)}")
    require(not unknown, f"training configuration contains unsupported fields: {', '.join(unknown)}")
    require(config["schema_version"] == CONFIG_VERSION, "unsupported training configuration schema")
    require(isinstance(config["experiment_id"], str) and config["experiment_id"].strip(), "experiment_id is required")
    require(isinstance(config["seed"], int) and config["seed"] >= 0, "seed must be a non-negative integer")
    require(config["optimizer"] == "ADAM", "only the predeclared ADAM optimizer is implemented")
    require(isinstance(config["learning_rate"], (int, float)) and 0 < config["learning_rate"] <= 1, "invalid learning rate")
    require(isinstance(config["max_iterations"], int) and config["max_iterations"] > 0, "max_iterations must be positive")
    require(isinstance(config["l2_candidates"], list) and config["l2_candidates"], "l2_candidates must be non-empty")
    require(all(isinstance(value, (int, float)) and value >= 0 and math.isfinite(value) for value in config["l2_candidates"]), "invalid L2 candidate")
    require(len(set(config["l2_candidates"])) == len(config["l2_candidates"]), "duplicate L2 candidates")
    require(isinstance(config["threshold_candidates"], list) and config["threshold_candidates"], "threshold_candidates must be non-empty")
    require(all(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 < value < 1
                for value in config["threshold_candidates"]), "invalid threshold candidate")
    require(len(set(config["threshold_candidates"])) == len(config["threshold_candidates"]), "duplicate threshold candidates")
    require(config["class_weight"] in {"NONE", "BALANCED"}, "unsupported class_weight policy")
    require(config["selection_metric"] in ALLOWED_SELECTION_METRICS, "unsupported selection metric")
    require(isinstance(config["standardize"], bool), "standardize must be boolean")
    require(isinstance(config["bootstrap_samples"], int) and config["bootstrap_samples"] >= 0, "bootstrap_samples must be non-negative")
    require(isinstance(config["confidence_level"], (int, float)) and 0 < config["confidence_level"] < 1, "invalid confidence level")
    require(config["device"] in {"cpu", "cuda"}, "device must be cpu or cuda")
    if real_run:
        require(config["device"] == "cuda", "real HelixGuard fitting requires the approved CUDA configuration")
        require(torch.cuda.is_available(), "approved CUDA device is unavailable")


def _validate_arrays(x: np.ndarray, y: np.ndarray, name: str) -> None:
    require(isinstance(x, np.ndarray) and x.ndim == 2 and x.shape[0] > 0, f"{name} features must be a non-empty matrix")
    require(x.dtype == np.float32, f"{name} features must be float32")
    require(np.isfinite(x).all(), f"{name} features contain non-finite values")
    require(isinstance(y, np.ndarray) and y.ndim == 1 and len(y) == len(x), f"{name} labels are misaligned")
    require(set(np.unique(y)).issubset({0, 1}) and len(np.unique(y)) == 2, f"{name} must contain both binary classes")


def _sigmoid_numpy(values: np.ndarray) -> np.ndarray:
    values = np.clip(values.astype(np.float64), -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-values))


def _auroc(y: np.ndarray, scores: np.ndarray) -> float:
    positives = scores[y == 1]
    negatives = scores[y == 0]
    require(len(positives) > 0 and len(negatives) > 0, "AUROC requires both classes")
    comparisons = positives[:, None] - negatives[None, :]
    return float((np.sum(comparisons > 0) + 0.5 * np.sum(comparisons == 0)) / comparisons.size)


def _average_precision(y: np.ndarray, scores: np.ndarray) -> float:
    """Area under the stepwise precision-recall curve (average precision)."""
    positives = int(np.sum(y == 1))
    require(positives > 0, "AUPRC requires positive observations")
    order = np.argsort(-scores, kind="stable")
    ranked = y[order]
    true_positives = np.cumsum(ranked == 1)
    ranks = np.arange(1, len(ranked) + 1)
    precision = true_positives / ranks
    return float(np.sum(precision[ranked == 1]) / positives)


def _expected_calibration_error(y: np.ndarray, scores: np.ndarray, bins: int = 10) -> float:
    total = len(y)
    error = 0.0
    for index in range(bins):
        lower = index / bins
        upper = (index + 1) / bins
        selected = (scores >= lower) & (scores < upper if index < bins - 1 else scores <= upper)
        if np.any(selected):
            error += float(np.sum(selected) / total) * abs(float(np.mean(scores[selected])) - float(np.mean(y[selected])))
    return error


def metrics(y: np.ndarray, scores: np.ndarray, threshold: float) -> dict[str, Any]:
    predicted = (scores >= threshold).astype(np.int64)
    tp = int(np.sum((y == 1) & (predicted == 1)))
    tn = int(np.sum((y == 0) & (predicted == 0)))
    fp = int(np.sum((y == 0) & (predicted == 1)))
    fn = int(np.sum((y == 1) & (predicted == 0)))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    negative_precision = tn / (tn + fn) if tn + fn else 0.0
    negative_recall = specificity
    positive_f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    negative_f1 = 2 * negative_precision * negative_recall / (negative_precision + negative_recall) if negative_precision + negative_recall else 0.0
    mcc_denominator = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = (tp * tn - fp * fn) / mcc_denominator if mcc_denominator else 0.0
    return {
        "accuracy": float((tp + tn) / len(y)), "precision": float(precision),
        "recall": float(recall), "specificity": float(specificity),
        "macro_f1": float((positive_f1 + negative_f1) / 2), "mcc": float(mcc),
        "auroc": _auroc(y, scores), "auprc": _average_precision(y, scores),
        "brier_score": float(np.mean(np.square(scores.astype(np.float64) - y))),
        "ece_10_bin": _expected_calibration_error(y, scores),
        "confusion_matrix": {"tp": tp, "tn": tn, "fp": fp, "fn": fn},
        "threshold": float(threshold),
    }


def _fit_once(x: np.ndarray, y: np.ndarray, config: dict[str, Any], l2: float) -> tuple[np.ndarray, float, list[float]]:
    device = torch.device(config["device"])
    torch.manual_seed(config["seed"])
    if device.type == "cuda":
        torch.cuda.manual_seed_all(config["seed"])
        torch.use_deterministic_algorithms(True)
    features = torch.as_tensor(x, dtype=torch.float32, device=device)
    labels = torch.as_tensor(y, dtype=torch.float32, device=device)
    weight = torch.zeros(features.shape[1], dtype=torch.float32, device=device, requires_grad=True)
    bias = torch.zeros((), dtype=torch.float32, device=device, requires_grad=True)
    optimizer = torch.optim.Adam([weight, bias], lr=float(config["learning_rate"]))
    sample_weight = torch.ones_like(labels)
    if config["class_weight"] == "BALANCED":
        positives = torch.sum(labels == 1)
        negatives = torch.sum(labels == 0)
        sample_weight = torch.where(labels == 1, labels.numel() / (2 * positives), labels.numel() / (2 * negatives))
    history: list[float] = []
    for _ in range(config["max_iterations"]):
        optimizer.zero_grad(set_to_none=True)
        logits = features @ weight + bias
        per_record = torch.nn.functional.binary_cross_entropy_with_logits(logits, labels, reduction="none")
        loss = torch.mean(per_record * sample_weight) + float(l2) * torch.sum(weight * weight)
        require(torch.isfinite(loss).item(), "training loss became non-finite")
        loss.backward()
        optimizer.step()
        history.append(float(loss.detach().cpu()))
    return weight.detach().cpu().numpy(), float(bias.detach().cpu()), history


def _bootstrap_intervals(y: np.ndarray, scores: np.ndarray, threshold: float, config: dict[str, Any]) -> dict[str, list[float] | None]:
    count = config["bootstrap_samples"]
    names = ("accuracy", "precision", "recall", "specificity", "macro_f1", "mcc", "auroc", "auprc", "brier_score")
    if count == 0:
        return {name: None for name in names}
    rng = np.random.default_rng(config["seed"])
    values = {name: [] for name in names}
    positive = np.flatnonzero(y == 1)
    negative = np.flatnonzero(y == 0)
    for _ in range(count):
        indices = np.concatenate((rng.choice(positive, len(positive), replace=True), rng.choice(negative, len(negative), replace=True)))
        sampled = metrics(y[indices], scores[indices], threshold)
        for name in names:
            values[name].append(sampled[name])
    alpha = (1 - float(config["confidence_level"])) / 2
    return {name: [float(np.quantile(items, alpha)), float(np.quantile(items, 1 - alpha))] for name, items in values.items()}


def fit_and_select(x_train: np.ndarray, y_train: np.ndarray, x_validation: np.ndarray,
                   y_validation: np.ndarray, config: dict[str, Any], *, real_run: bool = False) -> dict[str, Any]:
    validate_config(config, real_run=real_run)
    _validate_arrays(x_train, y_train, "training")
    _validate_arrays(x_validation, y_validation, "validation")
    require(x_train.shape[1] == x_validation.shape[1], "train/validation feature dimensions differ")
    mean = x_train.mean(axis=0, dtype=np.float64).astype(np.float32) if config["standardize"] else np.zeros(x_train.shape[1], dtype=np.float32)
    scale = x_train.std(axis=0, dtype=np.float64).astype(np.float32) if config["standardize"] else np.ones(x_train.shape[1], dtype=np.float32)
    scale[scale < 1e-8] = 1.0
    train = ((x_train - mean) / scale).astype(np.float32)
    validation = ((x_validation - mean) / scale).astype(np.float32)
    candidates = []
    for l2 in config["l2_candidates"]:
        weight, bias, history = _fit_once(train, y_train, config, float(l2))
        scores = _sigmoid_numpy(validation @ weight + bias)
        for threshold in config["threshold_candidates"]:
            result = metrics(y_validation, scores, float(threshold))
            candidates.append({"l2": float(l2), "threshold": float(threshold), "metrics": result,
                               "weight": weight, "bias": bias, "loss_history": history})
    selected = max(candidates, key=lambda item: (item["metrics"][config["selection_metric"]], item["metrics"]["auroc"], -item["l2"], -item["threshold"]))
    selected["confidence_intervals"] = _bootstrap_intervals(y_validation,
        _sigmoid_numpy(validation @ selected["weight"] + selected["bias"]), selected["threshold"], config)
    selected["mean"] = mean
    selected["scale"] = scale
    selected["candidate_summary"] = [
        {"l2": item["l2"], "threshold": item["threshold"], "metrics": item["metrics"],
         "final_loss": item["loss_history"][-1]} for item in candidates
    ]
    return selected
