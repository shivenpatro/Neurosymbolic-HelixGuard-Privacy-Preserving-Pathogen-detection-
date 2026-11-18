"""v2 assessment layer: input size guard, familiarity band, verdict and confidence tier.

Pure functions with no model, file or network access, so every rule is unit-testable.  Thresholds come from
development data only (see outputs/v2_familiarity_evidence_corrected.json and outputs/v2_release/selective_policy_exploratory15.json).
The verdict is a screening lean, never a clinical diagnosis.
"""

from __future__ import annotations

from typing import Any

SIZE_MIN_BASES = 500_000          # smallest bacterial genome in the training range
SIZE_MAX_BASES = 13_000_000       # largest bacterial genome in the training range
MIN_CLEAN_BASES = 250_000         # A/C/G/T bases usable for windows
MIN_WINDOWS = 16

# nearest-training-genome containment (FracMinHash, k=31, scaled=1000) -> band.  AUROC by band on development
# genomes after the lookup correction: 0.968, 0.917, 0.760, 0.674
# (outputs/v2_familiarity_evidence_corrected.json). Cut-offs are unchanged.
FAMILIARITY_BANDS = (("VERY_FAMILIAR", 0.30), ("FAMILIAR", 0.05), ("DISTANT", 0.005), ("UNFAMILIAR", 0.0))

VERDICT_LIKELY = "PATHOGEN_CAPACITY_LIKELY"
VERDICT_UNLIKELY = "PATHOGEN_CAPACITY_UNLIKELY"
VERDICT_UNCERTAIN = "PATHOGEN_CAPACITY_UNCERTAIN"
TIERS = ("HIGH", "MEDIUM", "LOW")


def size_guard(total_bases: int, clean_bases: int, windows_available: int) -> dict[str, Any]:
    """Reject inputs that are outside the range the model was trained and calibrated on."""
    if total_bases < SIZE_MIN_BASES:
        return {"status": "INPUT_TOO_SMALL", "reason": f"{total_bases:,} bases is below the {SIZE_MIN_BASES:,}-base minimum for a bacterial genome assembly", "usable": False}
    if total_bases > SIZE_MAX_BASES:
        return {"status": "INPUT_TOO_LARGE", "reason": f"{total_bases:,} bases is above the {SIZE_MAX_BASES:,}-base maximum seen in training; not a typical bacterial genome", "usable": False}
    if clean_bases < MIN_CLEAN_BASES or windows_available < MIN_WINDOWS:
        return {"status": "INSUFFICIENT_CLEAN_SEQUENCE", "reason": "too few unambiguous A/C/G/T windows for a reliable embedding", "usable": False}
    return {"status": "OK", "reason": "within the trained size range", "usable": True}


def familiarity_band(nearest_containment: float) -> str:
    if not 0.0 <= nearest_containment <= 1.0:
        raise ValueError("containment must be within [0, 1]")
    for name, lower in FAMILIARITY_BANDS:
        if nearest_containment >= lower:
            return name
    return "UNFAMILIAR"


def verdict(probability: float, policy: dict[str, Any]) -> str:
    """Three-way screening lean from the calibrated probability and the frozen policy cut-offs."""
    if not 0.0 <= probability <= 1.0:
        raise ValueError("probability must be within [0, 1]")
    if policy.get("status") != "POLICY_FROZEN":
        return VERDICT_LIKELY if probability >= 0.5 else VERDICT_UNLIKELY
    if probability >= float(policy["positive_acceptance_threshold"]):
        return VERDICT_LIKELY
    if probability <= float(policy["negative_acceptance_threshold"]):
        return VERDICT_UNLIKELY
    return VERDICT_UNCERTAIN


def confidence_tier(probability: float, head_disagreement: float, policy: dict[str, Any], band: str) -> dict[str, Any]:
    """HIGH only if the exploratory-15% policy accepts the call AND the genome is familiar; LOW otherwise."""
    accepted = (
        policy.get("status") == "POLICY_FROZEN"
        and head_disagreement <= float(policy["maximum_disagreement_threshold"])
        and (probability >= float(policy["positive_acceptance_threshold"]) or probability <= float(policy["negative_acceptance_threshold"]))
    )
    if accepted and band in {"VERY_FAMILIAR", "FAMILIAR"}:
        tier, why = "HIGH", "probability is decisive, the 20 uncertainty heads agree, and the genome is familiar"
    elif accepted:
        tier, why = "MEDIUM", "probability is decisive and the heads agree, but the genome is only distantly related to the training genomes"
    else:
        tier, why = "LOW", "borderline probability, head disagreement, or no accepting policy"
    if band == "UNFAMILIAR":
        tier, why = "LOW", "the genome has almost no close relative in the training genomes; generalisation is limited and has not been independently validated"
    return {
        "tier": tier, "reason": why, "policy_status": policy.get("status"), "familiarity_band": band,
        "policy_is_exploratory": True,
        "policy_note": "tier cut-offs use an error cap of 15%, chosen after the 10% rule found no valid setting; development data only",
        "requires_review": True,
    }


def assess(probability: float, head_disagreement: float, nearest_containment: float, policy: dict[str, Any],
           size: dict[str, Any]) -> dict[str, Any]:
    """Single entry point used by the report builder."""
    if not size.get("usable"):
        return {"verdict": "NO_RESULT_INPUT_NOT_SUPPORTED", "size_guard": size, "confidence": None, "familiarity": None,
                "requires_review": True}
    band = familiarity_band(nearest_containment)
    return {
        "verdict": verdict(probability, policy), "size_guard": size,
        "familiarity": {"band": band, "nearest_training_containment": nearest_containment},
        "confidence": confidence_tier(probability, head_disagreement, policy, band), "requires_review": True,
    }


# ---------------------------------------------------------------------------------------------------------------
# Neuro-symbolic reconciliation. Two separate channels meet here:
#   neural channel   -> the three-way screening lean from the calibrated probability (never modified below)
#   symbolic channel -> the hierarchical verifier status for the supplied gene-annotation evidence
# The result is a REVIEW DISPOSITION.  By design neither channel overrides the other: the verdict string and the
# probability pass through unchanged, and the evidence is never used as a label.
# ---------------------------------------------------------------------------------------------------------------
PDA_COMPLETE = "FORMALLY_COMPLETE"
PDA_INVALID = frozenset({"VIOLATION", "CONFLICT"})

D_ALIGNED = "EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW"
D_CONFLICT = "CONFLICT_REVIEW"
D_INCOMPLETE = "INCOMPLETE_EVIDENCE_REVIEW"
D_UNCERTAIN_COMPLETE = "NEURAL_UNCERTAIN_EVIDENCE_COMPLETE_REVIEW"

DISPOSITION_MEANING = {
    D_ALIGNED: "Neural lean is positive and the supplied gene evidence forms a complete, valid mechanism hierarchy. "
               "This is a review-routing outcome, not biological confirmation; expert review is still required.",
    D_CONFLICT: "Conservative review routing: either the neural lean is negative while the mechanism hierarchy is "
                "complete, or the verifier found invalid evidence. These conditions do not establish a biological "
                "contradiction, and the neural score is unchanged.",
    D_INCOMPLETE: "No complete, valid evidence hierarchy was supplied, so only the neural lean is available.",
    D_UNCERTAIN_COMPLETE: "The neural lean is uncertain while the supplied evidence forms a complete, valid mechanism "
                          "hierarchy. The evidence is reported but does not resolve the uncertainty.",
}


def reconcile_disposition(verdict_label: str, pda_status: str) -> str:
    """Map (neural lean, verifier status) to a review disposition.  Pure and total over the known inputs."""
    if verdict_label not in {VERDICT_LIKELY, VERDICT_UNLIKELY, VERDICT_UNCERTAIN}:
        raise ValueError(f"unsupported verdict for reconciliation: {verdict_label}")
    if pda_status in PDA_INVALID:
        return D_CONFLICT
    if pda_status == PDA_COMPLETE:
        return {VERDICT_LIKELY: D_ALIGNED, VERDICT_UNLIKELY: D_CONFLICT,
                VERDICT_UNCERTAIN: D_UNCERTAIN_COMPLETE}[verdict_label]
    return D_INCOMPLETE
