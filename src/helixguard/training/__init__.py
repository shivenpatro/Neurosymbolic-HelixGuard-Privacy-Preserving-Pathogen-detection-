"""Gate-enforced downstream classifier training support."""

from .logistic import TrainingError, fit_and_select, validate_config

__all__ = ["TrainingError", "fit_and_select", "validate_config"]
