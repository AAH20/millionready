"""Executable change proofs for MillionReady."""

from .engine import compare
from .models import ChangeReport, ProofContract

__all__ = ["ChangeReport", "ProofContract", "compare"]
__version__ = "0.1.0"
