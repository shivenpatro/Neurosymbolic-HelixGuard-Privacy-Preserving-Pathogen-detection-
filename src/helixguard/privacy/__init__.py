"""Synthetic-only CKKS client/server demonstration components."""

from .ckks_client import CKKSClient
from .ckks_server import SyntheticLinearHead, evaluate_encrypted_request

__all__ = ["CKKSClient", "SyntheticLinearHead", "evaluate_encrypted_request"]
