"""
src/verticals/base.py
=====================
Shared data provenance taxonomy, feature specifications, and abstract
base classes for all X-Pand business verticals.

Design principles:
  1. Every feature carries an explicit DataProvenance tag.
  2. ML predictions (demand / probability) are strictly separated from
     financial projections (user assumptions + economics engine).
  3. Transparency disclosures travel with every prediction response so
     the UI never presents synthetic or proxy scores as validated outcomes.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, List, Optional, Any


class DataProvenance(str, Enum):
    """Explicit classification of where a feature or target comes from."""
    OBSERVED = "observed"            # Direct measurement (WorldPop raster, OSM POI count, SRTM DEM)
    PUBLIC_PROXY = "public_proxy"    # Real public data used as a proxy (VIIRS nightlights -> activity)
    ESTIMATED = "estimated"          # Model-derived or spatially inferred value
    USER_ASSUMPTION = "user_input"   # User-supplied financial/operational assumption
    SYNTHETIC = "synthetic"          # Generated for prototyping / demos only


@dataclass(frozen=True)
class FeatureSpec:
    """Metadata describing a single feature in a vertical pipeline."""
    name: str
    provenance: DataProvenance
    source: str
    description: str
    category: str = "general"
    used_by_current_model: bool = True

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["provenance"] = self.provenance.value
        return d


@dataclass
class DataConfidenceReport:
    """
    Transparent provenance summary attached to predictions.

    Confidence thresholds (based on share of observed + public_proxy features):
      - high:     >= 70%
      - moderate: >= 50% and < 70%
      - low:      < 50%
    """
    level: str
    observed_count: int
    proxy_count: int
    estimated_count: int
    synthetic_count: int
    total_features: int
    real_or_proxy_ratio: float
    labels_are_synthetic: bool
    disclosure: str
    feature_breakdown: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def build_confidence_report(
    feature_specs: List[FeatureSpec],
    labels_are_synthetic: bool = True,
    override_provenance: Optional[Dict[str, DataProvenance]] = None,
    include_breakdown: bool = False,
) -> DataConfidenceReport:
    """
    Compute a DataConfidenceReport from a list of FeatureSpec objects.

    Parameters
    ----------
    feature_specs : list of FeatureSpec
        Features active for the city/vertical being scored.
    labels_are_synthetic : bool
        Whether the ML model was trained on synthetic/proxy target labels.
    override_provenance : dict, optional
        Per-city overrides mapping feature name -> DataProvenance (e.g., when
        a non-Delhi city uses synthetic pop_density instead of WorldPop).
    include_breakdown : bool
        Include per-feature provenance list (useful for /predict detail view).
    """
    overrides = override_provenance or {}
    counts = {
        DataProvenance.OBSERVED: 0,
        DataProvenance.PUBLIC_PROXY: 0,
        DataProvenance.ESTIMATED: 0,
        DataProvenance.USER_ASSUMPTION: 0,
        DataProvenance.SYNTHETIC: 0,
    }
    breakdown: List[Dict[str, Any]] = []

    for spec in feature_specs:
        prov = overrides.get(spec.name, spec.provenance)
        counts[prov] += 1
        if include_breakdown:
            item = spec.to_dict()
            item["provenance"] = prov.value
            breakdown.append(item)

    total = len(feature_specs)
    real_or_proxy = counts[DataProvenance.OBSERVED] + counts[DataProvenance.PUBLIC_PROXY]
    ratio = round(real_or_proxy / total, 4) if total > 0 else 0.0

    if ratio >= 0.70:
        level = "high"
    elif ratio >= 0.50:
        level = "moderate"
    else:
        level = "low"

    # Never call a model "high" confidence on empirical outcomes if labels are synthetic
    parts = [
        f"{counts[DataProvenance.OBSERVED]}/{total} observed",
        f"{counts[DataProvenance.PUBLIC_PROXY]} public proxy",
        f"{counts[DataProvenance.ESTIMATED]} estimated",
        f"{counts[DataProvenance.SYNTHETIC]} synthetic",
    ]
    if labels_are_synthetic:
        disclosure = (
            f"Feature coverage: {', '.join(parts)}. "
            "Model trained on synthetic profitability labels — scores reflect "
            "pattern-based location estimates, not empirically validated commercial outcomes."
        )
    else:
        disclosure = (
            f"Feature coverage: {', '.join(parts)}. "
            "Model validated on observed business outcomes."
        )

    return DataConfidenceReport(
        level=level,
        observed_count=counts[DataProvenance.OBSERVED],
        proxy_count=counts[DataProvenance.PUBLIC_PROXY],
        estimated_count=counts[DataProvenance.ESTIMATED],
        synthetic_count=counts[DataProvenance.SYNTHETIC],
        total_features=total,
        real_or_proxy_ratio=ratio,
        labels_are_synthetic=labels_are_synthetic,
        disclosure=disclosure,
        feature_breakdown=breakdown,
    )


class BaseVertical(ABC):
    """Abstract interface for a business vertical."""

    key: str
    display_name: str

    @abstractmethod
    def get_feature_specs(self) -> List[FeatureSpec]:
        """Return ordered feature specs with provenance tags."""

    @abstractmethod
    def default_economic_params(self, city_key: str = "delhi") -> Dict[str, Any]:
        """Return default user-editable economic assumptions for this vertical."""

    @abstractmethod
    def calculate_economics(
        self,
        ml_probability: float,
        features: Dict[str, float],
        city_key: str = "delhi",
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Convert ML location signal + user assumptions into financial projections."""
