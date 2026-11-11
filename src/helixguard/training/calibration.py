"""Calibration, head-bootstrap uncertainty and selective prediction utilities.

The functions in this module operate only on arrays supplied by a caller.  They
do not know where a test cohort lives, which makes the development-only data
boundary explicit and testable.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Any, Iterable

import numpy as np


EPSILON = 1e-12
CALIBRATION_SCHEMA = "helixguard-calibration-result-v2"
SELECTIVE_POLICY_SCHEMA = "helixguard-selective-policy-v2"
UNCERTAINTY_SEMANTICS = "HEAD_BOOTSTRAP_DISAGREEMENT"


class CalibrationError(ValueError):
    """Raised when calibration inputs or constraints are invalid."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise CalibrationError(message)


def _as_binary_labels(labels: np.ndarray) -> np.ndarray:
    value = np.asarray(labels, dtype=np.int64)
    _require(value.ndim == 1 and value.size > 1, "labels must be a non-empty vector")
    _require(set(np.unique(value)) == {0, 1}, "labels must contain both binary classes")
    return value


def probabilities_to_logits(probabilities: np.ndarray) -> np.ndarray:
    values = np.asarray(probabilities, dtype=np.float64)
    _require(values.ndim == 1 and values.size > 1, "probabilities must be a vector")
    _require(np.isfinite(values).all(), "probabilities contain non-finite values")
    _require(np.all((values >= 0.0) & (values <= 1.0)), "probabilities must be in [0, 1]")
    clipped = np.clip(values, EPSILON, 1.0 - EPSILON)
    return np.log(clipped) - np.log1p(-clipped)


def sigmoid(logits: np.ndarray) -> np.ndarray:
    values = np.clip(np.asarray(logits, dtype=np.float64), -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-values))


def _log_loss(labels: np.ndarray, probabilities: np.ndarray) -> float:
    p = np.clip(probabilities, EPSILON, 1.0 - EPSILON)
    return float(-np.mean(labels * np.log(p) + (1 - labels) * np.log1p(-p)))


def _reliability_bins(labels: np.ndarray, probabilities: np.ndarray, *, bins: int,
                      adaptive: bool) -> list[dict[str, Any]]:
    _require(bins >= 2, "at least two reliability bins are required")
    n = labels.size
    groups: list[np.ndarray] = []
    if adaptive:
        order = np.argsort(probabilities, kind="stable")
        groups = [part for part in np.array_split(order, min(bins, n)) if part.size]
    else:
        for index in range(bins):
            lower, upper = index / bins, (index + 1) / bins
            mask = (probabilities >= lower) & (
                probabilities < upper if index < bins - 1 else probabilities <= upper
            )
            indices = np.flatnonzero(mask)
            if indices.size:
                groups.append(indices)
    result = []
    for index, selected in enumerate(groups):
        confidence = float(np.mean(probabilities[selected]))
        observed = float(np.mean(labels[selected]))
        result.append({
            "bin": index,
            "count": int(selected.size),
            "mean_probability": confidence,
            "observed_frequency": observed,
            "absolute_gap": abs(confidence - observed),
            "minimum_probability": float(np.min(probabilities[selected])),
            "maximum_probability": float(np.max(probabilities[selected])),
        })
    return result


def calibration_metrics(labels: np.ndarray, probabilities: np.ndarray, *, bins: int = 10) -> dict[str, Any]:
    y = _as_binary_labels(labels)
    p = np.asarray(probabilities, dtype=np.float64)
    _require(p.shape == y.shape and np.isfinite(p).all(), "probabilities are misaligned or non-finite")
    _require(np.all((p >= 0.0) & (p <= 1.0)), "probabilities must be in [0, 1]")
    equal_width = _reliability_bins(y, p, bins=bins, adaptive=False)
    adaptive = _reliability_bins(y, p, bins=bins, adaptive=True)

    def weighted_gap(rows: list[dict[str, Any]]) -> float:
        return float(sum(row["count"] * row["absolute_gap"] for row in rows) / y.size)

    all_gaps = [row["absolute_gap"] for row in equal_width]
    return {
        "record_count": int(y.size),
        "positive_count": int(np.sum(y == 1)),
        "negative_count": int(np.sum(y == 0)),
        "brier_score": float(np.mean(np.square(p - y))),
        "log_loss": _log_loss(y, p),
        "ece_10_bin": weighted_gap(equal_width),
        "adaptive_ece_10_bin": weighted_gap(adaptive),
        "maximum_calibration_error": float(max(all_gaps, default=0.0)),
        "reliability_curve_equal_width": equal_width,
        "reliability_curve_adaptive": adaptive,
    }


@dataclass(frozen=True)
class Calibrator:
    method: str
    slope: float
    intercept: float
    temperature: float | None = None

    def apply_logits(self, logits: np.ndarray) -> np.ndarray:
        values = np.asarray(logits, dtype=np.float64)
        _require(np.isfinite(values).all(), "logits contain non-finite values")
        return sigmoid(values * self.slope + self.intercept)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _golden_section_minimum(function: Any, lower: float, upper: float,
                            iterations: int = 120) -> float:
    ratio = (math.sqrt(5.0) - 1.0) / 2.0
    left, right = float(lower), float(upper)
    c = right - ratio * (right - left)
    d = left + ratio * (right - left)
    fc, fd = function(c), function(d)
    for _ in range(iterations):
        if fc <= fd:
            right, d, fd = d, c, fc
            c = right - ratio * (right - left)
            fc = function(c)
        else:
            left, c, fc = c, d, fd
            d = left + ratio * (right - left)
            fd = function(d)
    return (left + right) / 2.0


def fit_temperature(logits: np.ndarray, labels: np.ndarray) -> Calibrator:
    values = np.asarray(logits, dtype=np.float64)
    y = _as_binary_labels(labels)
    _require(values.shape == y.shape and np.isfinite(values).all(), "logits are misaligned or non-finite")

    def objective(log_temperature: float) -> float:
        return _log_loss(y, sigmoid(values / math.exp(log_temperature)))

    log_temperature = _golden_section_minimum(objective, math.log(0.05), math.log(20.0))
    temperature = math.exp(log_temperature)
    return Calibrator("TEMPERATURE_SCALING", 1.0 / temperature, 0.0, temperature)


def fit_platt(logits: np.ndarray, labels: np.ndarray) -> Calibrator:
    values = np.asarray(logits, dtype=np.float64)
    y = _as_binary_labels(labels).astype(np.float64)
    _require(values.shape == y.shape and np.isfinite(values).all(), "logits are misaligned or non-finite")
    design = np.column_stack((values, np.ones_like(values)))
    parameters = np.array([1.0, 0.0], dtype=np.float64)
    previous = math.inf
    for _ in range(200):
        probabilities = sigmoid(design @ parameters)
        loss = _log_loss(y, probabilities)
        gradient = design.T @ (probabilities - y) / y.size
        weight = np.maximum(probabilities * (1.0 - probabilities), 1e-9)
        hessian = (design.T * weight) @ design / y.size
        hessian += np.eye(2, dtype=np.float64) * 1e-9
        step = np.linalg.solve(hessian, gradient)
        scale = 1.0
        while scale > 1e-8:
            candidate = parameters - scale * step
            if _log_loss(y, sigmoid(design @ candidate)) <= loss:
                parameters = candidate
                break
            scale *= 0.5
        if abs(previous - loss) < 1e-12 or np.linalg.norm(scale * step) < 1e-10:
            break
        previous = loss
    _require(np.isfinite(parameters).all(), "Platt optimization failed")
    return Calibrator("PLATT_SCALING", float(parameters[0]), float(parameters[1]))


def grouped_stratified_folds(labels: np.ndarray, groups: Iterable[str], *, folds: int = 5,
                             seed: int = 20261109) -> np.ndarray:
    y = _as_binary_labels(labels)
    group_array = np.asarray(list(groups), dtype=str)
    _require(group_array.shape == y.shape, "groups are misaligned with labels")
    _require(np.all(np.char.str_len(group_array) > 0), "group identifiers must be non-empty")
    unique = np.unique(group_array)
    _require(unique.size >= folds, "fewer unique groups than folds")
    rng = np.random.default_rng(seed)
    tie_break = {group: float(rng.random()) for group in unique}
    records = []
    for group in unique:
        indices = np.flatnonzero(group_array == group)
        records.append((group, indices, int(np.sum(y[indices] == 1)), int(np.sum(y[indices] == 0))))
    records.sort(key=lambda row: (-(row[2] + row[3]), -abs(row[2] - row[3]), tie_break[row[0]], row[0]))
    assignments = np.full(y.size, -1, dtype=np.int64)
    fold_pos = np.zeros(folds, dtype=np.int64)
    fold_neg = np.zeros(folds, dtype=np.int64)
    for group, indices, positive, negative in records:
        target = min(range(folds), key=lambda index: (
            fold_pos[index] + fold_neg[index],
            fold_pos[index] if positive >= negative else fold_neg[index],
            index,
        ))
        assignments[indices] = target
        fold_pos[target] += positive
        fold_neg[target] += negative
    _require(np.all(assignments >= 0), "fold assignment is incomplete")
    _require(all(np.any(assignments == index) for index in range(folds)), "an empty fold was produced")
    return assignments


def compare_calibrators_grouped_cv(logits: np.ndarray, labels: np.ndarray, groups: Iterable[str], *,
                                   folds: int = 5, seed: int = 20261109,
                                   temperature_preference_delta: float = 0.002) -> dict[str, Any]:
    values = np.asarray(logits, dtype=np.float64)
    y = _as_binary_labels(labels)
    group_array = np.asarray(list(groups), dtype=str)
    _require(values.shape == y.shape and np.isfinite(values).all(), "logits are misaligned or non-finite")
    _require(group_array.shape == y.shape, "groups are misaligned with labels")
    assignments = grouped_stratified_folds(y, group_array, folds=folds, seed=seed)
    out_of_fold = {
        "TEMPERATURE_SCALING": np.full(y.size, np.nan, dtype=np.float64),
        "PLATT_SCALING": np.full(y.size, np.nan, dtype=np.float64),
    }
    fold_rows = []
    for fold in range(folds):
        validation = assignments == fold
        training = ~validation
        _require(set(np.unique(y[training])) == {0, 1}, f"fold {fold} training lacks a class")
        temperature = fit_temperature(values[training], y[training])
        platt = fit_platt(values[training], y[training])
        for calibrator in (temperature, platt):
            out_of_fold[calibrator.method][validation] = calibrator.apply_logits(values[validation])
        fold_rows.append({
            "fold": fold,
            "validation_records": int(np.sum(validation)),
            "validation_positive": int(np.sum(y[validation] == 1)),
            "validation_negative": int(np.sum(y[validation] == 0)),
            "validation_groups": int(np.unique(group_array[validation]).size),
        })
    method_results = {}
    for method, probabilities in out_of_fold.items():
        _require(np.isfinite(probabilities).all(), f"{method} produced incomplete out-of-fold predictions")
        method_results[method] = calibration_metrics(y, probabilities)
    temperature_brier = method_results["TEMPERATURE_SCALING"]["brier_score"]
    platt_brier = method_results["PLATT_SCALING"]["brier_score"]
    if temperature_brier <= platt_brier + temperature_preference_delta:
        selected_method = "TEMPERATURE_SCALING"
        rationale = "TEMPERATURE_PREFERRED_WITHIN_BRIER_DELTA"
    elif platt_brier < temperature_brier:
        selected_method = "PLATT_SCALING"
        rationale = "LOWER_CROSS_VALIDATED_BRIER"
    else:
        selected_method = min(method_results, key=lambda name: method_results[name]["adaptive_ece_10_bin"])
        rationale = "ADAPTIVE_ECE_TIE_BREAK"
    final = fit_temperature(values, y) if selected_method == "TEMPERATURE_SCALING" else fit_platt(values, y)
    return {
        "schema_version": CALIBRATION_SCHEMA,
        "selection_scope": "DEVELOPMENT_ONLY_GROUPED_CROSS_VALIDATION",
        "fold_count": folds,
        "seed": seed,
        "temperature_preference_brier_delta": temperature_preference_delta,
        "folds": fold_rows,
        "uncalibrated_metrics": calibration_metrics(y, sigmoid(values)),
        "candidate_metrics_out_of_fold": method_results,
        "selected_method": selected_method,
        "selection_rationale": rationale,
        "fitted_calibrator": final.to_dict(),
        "fitted_in_sample_metrics": calibration_metrics(y, final.apply_logits(values)),
    }


def fit_bootstrap_linear_heads(features: np.ndarray, labels: np.ndarray, groups: Iterable[str], *,
                               count: int = 20, seed: int = 20261109,
                               learning_rate: float = 0.05, iterations: int = 800,
                               l2: float = 1e-4) -> tuple[np.ndarray, np.ndarray, list[dict[str, Any]]]:
    """Fit deterministic class-stratified group-bootstrap logistic heads.

    This deliberately bootstraps only the linear head.  It therefore measures
    head instability over frozen embeddings, not total biological uncertainty.
    """
    x = np.asarray(features, dtype=np.float64)
    y = _as_binary_labels(labels).astype(np.float64)
    group_array = np.asarray(list(groups), dtype=str)
    _require(x.ndim == 2 and x.shape[0] == y.size and np.isfinite(x).all(), "features are invalid")
    _require(group_array.shape == y.shape, "groups are misaligned")
    _require(count > 0 and iterations > 0 and learning_rate > 0 and l2 >= 0, "invalid bootstrap configuration")
    rng = np.random.default_rng(seed)
    positive_groups = np.unique(group_array[y == 1])
    negative_groups = np.unique(group_array[y == 0])
    _require(positive_groups.size and negative_groups.size, "both group classes are required")
    weights, biases, receipts = [], [], []
    for head_index in range(count):
        sampled_groups = np.concatenate((
            rng.choice(positive_groups, positive_groups.size, replace=True),
            rng.choice(negative_groups, negative_groups.size, replace=True),
        ))
        multiplicity: dict[str, int] = {}
        for group in sampled_groups:
            multiplicity[str(group)] = multiplicity.get(str(group), 0) + 1
        indices = np.concatenate([
            np.repeat(np.flatnonzero(group_array == group), repeats)
            for group, repeats in sorted(multiplicity.items())
        ])
        local_x, local_y = x[indices], y[indices]
        weight = np.zeros(x.shape[1], dtype=np.float64)
        bias = 0.0
        positives, negatives = np.sum(local_y == 1), np.sum(local_y == 0)
        sample_weight = np.where(local_y == 1, local_y.size / (2 * positives), local_y.size / (2 * negatives))
        for step in range(iterations):
            probability = sigmoid(local_x @ weight + bias)
            residual = (probability - local_y) * sample_weight
            rate = learning_rate / math.sqrt(1.0 + step / 100.0)
            weight -= rate * ((local_x.T @ residual) / local_y.size + l2 * weight)
            bias -= rate * float(np.mean(residual))
        _require(np.isfinite(weight).all() and math.isfinite(bias), "bootstrap head became non-finite")
        weights.append(weight.astype(np.float32))
        biases.append(np.float32(bias))
        receipts.append({
            "head_index": head_index + 1,
            "sampled_group_draws": int(sampled_groups.size),
            "unique_sampled_groups": len(multiplicity),
            "sampled_records_with_multiplicity": int(indices.size),
            "positive_records": int(positives),
            "negative_records": int(negatives),
        })
    return np.stack(weights), np.asarray(biases, dtype=np.float32), receipts


def summarize_head_disagreement(primary_probability: float, bootstrap_probabilities: np.ndarray,
                                *, decision_threshold: float = 0.5) -> dict[str, Any]:
    values = np.asarray(bootstrap_probabilities, dtype=np.float64)
    _require(values.ndim == 1 and values.size > 0 and np.isfinite(values).all(), "bootstrap probabilities are invalid")
    _require(np.all((values >= 0) & (values <= 1)), "bootstrap probabilities must be in [0, 1]")
    primary_vote = int(primary_probability >= decision_threshold)
    votes = (values >= decision_threshold).astype(np.int64)
    return {
        "uncertainty_status": UNCERTAINTY_SEMANTICS,
        "bootstrap_head_count": int(values.size),
        "bootstrap_probability_standard_deviation": float(np.std(values, ddof=1 if values.size > 1 else 0)),
        "bootstrap_probability_interval_5_95": [float(np.quantile(values, 0.05)), float(np.quantile(values, 0.95))],
        "ensemble_vote_agreement": float(np.mean(votes == primary_vote)),
    }


def _threshold_grid(values: np.ndarray, grid_size: int) -> np.ndarray:
    """Deterministic candidate thresholds: all unique values, or evenly spaced quantiles of them."""
    unique = np.unique(values)
    if unique.size <= grid_size:
        return unique
    positions = np.linspace(0, unique.size - 1, grid_size).round().astype(np.int64)
    return np.unique(unique[positions])


def search_selective_policy(probabilities: np.ndarray, labels: np.ndarray, disagreement: np.ndarray, *,
                            minimum_per_class: int = 50, maximum_error: float = 0.10,
                            grid_size: int = 48) -> dict[str, Any]:
    p = np.asarray(probabilities, dtype=np.float64)
    y = _as_binary_labels(labels)
    d = np.asarray(disagreement, dtype=np.float64)
    _require(p.shape == y.shape == d.shape and np.isfinite(p).all() and np.isfinite(d).all(), "policy inputs are invalid")
    _require(np.all((p >= 0) & (p <= 1)) and np.all(d >= 0), "policy inputs are outside valid ranges")
    _require(minimum_per_class > 0 and 0 <= maximum_error < 0.5, "policy constraints are invalid")
    positive_thresholds = _threshold_grid(np.concatenate(([0.5], p[p >= 0.5], [1.0])), grid_size)
    negative_thresholds = _threshold_grid(np.concatenate(([0.0], p[p < 0.5], [0.5])), grid_size)
    disagreement_thresholds = _threshold_grid(np.concatenate((d, [float(np.max(d)) + EPSILON])), grid_size)
    best: tuple[Any, ...] | None = None
    best_payload: dict[str, Any] | None = None
    for positive in positive_thresholds:
        for negative in negative_thresholds:
            if negative >= positive:
                continue
            for maximum_disagreement in disagreement_thresholds:
                accepted_positive = (p >= positive) & (d <= maximum_disagreement)
                accepted_negative = (p <= negative) & (d <= maximum_disagreement)
                pos_count = int(np.sum(accepted_positive))
                neg_count = int(np.sum(accepted_negative))
                if pos_count < minimum_per_class or neg_count < minimum_per_class:
                    continue
                pos_error = float(np.mean(y[accepted_positive] != 1))
                neg_error = float(np.mean(y[accepted_negative] != 0))
                if pos_error > maximum_error or neg_error > maximum_error:
                    continue
                accepted = pos_count + neg_count
                total_error = float((np.sum(y[accepted_positive] != 1) + np.sum(y[accepted_negative] != 0)) / accepted)
                key = (accepted, -total_error, -max(pos_error, neg_error), -maximum_disagreement, positive - negative)
                if best is None or key > best:
                    best = key
                    best_payload = {
                        "positive_acceptance_threshold": float(positive),
                        "negative_acceptance_threshold": float(negative),
                        "maximum_disagreement_threshold": float(maximum_disagreement),
                        "accepted_positive_count": pos_count,
                        "accepted_negative_count": neg_count,
                        "positive_accepted_error": pos_error,
                        "negative_accepted_error": neg_error,
                        "overall_accepted_error": total_error,
                        "coverage": float(accepted / y.size),
                    }
    if best_payload is None:
        return {
            "schema_version": SELECTIVE_POLICY_SCHEMA,
            "status": "ALL_ABSTAIN",
            "reason": "NO_POLICY_SATISFIED_PREDECLARED_CONSTRAINTS",
            "minimum_accepted_per_class": minimum_per_class,
            "maximum_accepted_error_per_class": maximum_error,
        }
    return {
        "schema_version": SELECTIVE_POLICY_SCHEMA,
        "status": "POLICY_FROZEN",
        "minimum_accepted_per_class": minimum_per_class,
        "maximum_accepted_error_per_class": maximum_error,
        **best_payload,
    }


def apply_selective_policy(probability: float, disagreement: float, policy: dict[str, Any], *,
                           unseen_genus: bool = False, malformed_input: bool = False,
                           supported_domain: bool = True) -> dict[str, Any]:
    if malformed_input:
        return {"status": "ABSTAIN_REVIEW", "reason": "MALFORMED_INPUT", "requires_review": True}
    if not supported_domain:
        return {"status": "ABSTAIN_REVIEW", "reason": "UNSUPPORTED_DOMAIN", "requires_review": True}
    if unseen_genus:
        return {"status": "ABSTAIN_REVIEW", "reason": "UNSEEN_GENUS", "requires_review": True}
    if policy.get("status") != "POLICY_FROZEN":
        return {"status": "ABSTAIN_REVIEW", "reason": "ALL_ABSTAIN_POLICY", "requires_review": True}
    if disagreement > float(policy["maximum_disagreement_threshold"]):
        return {"status": "ABSTAIN_REVIEW", "reason": "HIGH_HEAD_DISAGREEMENT", "requires_review": True}
    if probability >= float(policy["positive_acceptance_threshold"]):
        return {"status": "RESEARCH_POSITIVE_ACCEPT", "reason": "SELECTIVE_POLICY", "requires_review": True}
    if probability <= float(policy["negative_acceptance_threshold"]):
        return {"status": "RESEARCH_NEGATIVE_ACCEPT", "reason": "SELECTIVE_POLICY", "requires_review": True}
    return {"status": "ABSTAIN_REVIEW", "reason": "PROBABILITY_IN_ABSTENTION_REGION", "requires_review": True}
