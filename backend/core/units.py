"""Unit handling without silent conversion (Section 11 & Decision 17)."""
from __future__ import annotations

from typing import Optional

UNIT_LABELS = {
    "kg": {"ar": "كيلوجرام", "en": "Kilogram (kg)"},
    "ton": {"ar": "طن متري", "en": "Metric Ton (ton)"},
    "sack": {"ar": "جوال", "en": "Sack"},
    "bag": {"ar": "كيس", "en": "Bag"},
}

FIXED_WEIGHT_KG = {
    "kg": 1.0,
    "ton": 1000.0,
}


def to_kg(quantity: float, unit: str, weight_per_unit_kg: Optional[float] = None) -> Optional[float]:
    """
    Convert quantity to kilograms ONLY when exact weight is defined.
    Returns None for sack/bag when weight_per_unit_kg is missing (Decision 17: no silent conversion).
    """
    if quantity < 0:
        raise ValueError("Quantity cannot be negative.")
    if unit in FIXED_WEIGHT_KG:
        return round(quantity * FIXED_WEIGHT_KG[unit], 4)
    if weight_per_unit_kg is not None and weight_per_unit_kg > 0:
        return round(quantity * weight_per_unit_kg, 4)
    return None


def price_per_kg(
    unit_price: float,
    unit: str,
    weight_per_unit_kg: Optional[float] = None,
) -> Optional[float]:
    """Compute comparable price per kg while preserving the original unit price."""
    factor = FIXED_WEIGHT_KG.get(unit) or (
        weight_per_unit_kg if weight_per_unit_kg and weight_per_unit_kg > 0 else None
    )
    if not factor:
        return None
    return round(unit_price / factor, 4)
