"""Production scorer adapter for the immutable fitted CKKS head."""

from __future__ import annotations

from typing import Any

import numpy as np


class FittedCKKSScorer:
    """Load TenSEAL only when genuine encrypted scoring is requested."""

    def score(self, vector: np.ndarray, *, record_id: str, accession: str | None) -> dict[str, Any]:
        from helixguard.privacy.capstone_integration import score_feature_vector
        return score_feature_vector(vector, record_id=record_id, accession=accession)
