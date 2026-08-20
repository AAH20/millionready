"""MillionReady public package API."""

from .engine import analyze
from .models import Objective, Report

__all__ = ["Objective", "Report", "analyze"]
__version__ = "0.1.0"
