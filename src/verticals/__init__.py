"""
src/verticals/__init__.py
=========================
Multi-vertical location intelligence architecture for X-Pand.

Separates:
  - Feature definitions & data provenance metadata
  - Economic / financial projection engines (user-configurable)
  - Optimization objectives
  - ML model bindings
"""

from src.verticals.base import (
    DataProvenance,
    FeatureSpec,
    DataConfidenceReport,
    BaseVertical,
)
from src.verticals.registry import (
    VERTICALS,
    get_vertical,
    list_verticals,
    get_vertical_confidence,
)

__all__ = [
    "DataProvenance",
    "FeatureSpec",
    "DataConfidenceReport",
    "BaseVertical",
    "VERTICALS",
    "get_vertical",
    "list_verticals",
    "get_vertical_confidence",
]
