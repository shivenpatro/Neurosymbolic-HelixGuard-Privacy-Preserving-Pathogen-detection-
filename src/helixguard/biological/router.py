"""Explicit domain routing for the bacteria-only capstone release."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class RouteDecision:
    route: str
    status: str
    reason: str
    preprocessing_contract: str | None

    def to_dict(self) -> dict[str, str | None]:
        return asdict(self)


def route_domain(*, domain: str, molecule_type: str) -> RouteDecision:
    """Route only explicitly declared domains; never infer biology from sequence."""
    normalized_domain = domain.strip().lower().replace("-", "_")
    normalized_molecule = molecule_type.strip().upper()
    if normalized_domain == "bacteria":
        if normalized_molecule != "DNA":
            return RouteDecision(
                "unsupported",
                "UNSUPPORTED_MOLECULE_FOR_BACTERIAL_ROUTE",
                "The active bacterial encoder contract accepts DNA only.",
                None,
            )
        return RouteDecision(
            "bacterial_dna",
            "ACTIVE_RESEARCH_ROUTE",
            "Bacterial DNA is the only enabled capstone domain.",
            "helixguard-bacterial-dna-v1",
        )
    if normalized_domain in {"virus", "viral", "viral_dna", "viral_rna"}:
        return RouteDecision(
            "viral_dna" if normalized_molecule == "DNA" else "viral_rna",
            "DISABLED_BY_SCOPE",
            "Viral routes are paused until independent labels and preprocessing are validated.",
            None,
        )
    if normalized_domain in {"fungus", "fungi", "fungal"}:
        return RouteDecision(
            "fungal",
            "DISABLED_BY_SCOPE",
            "The fungal route is paused until an independently labelled benchmark is validated.",
            None,
        )
    return RouteDecision(
        "unsupported",
        "UNSUPPORTED_DOMAIN",
        "The declared biological domain is not supported by this release.",
        None,
    )
