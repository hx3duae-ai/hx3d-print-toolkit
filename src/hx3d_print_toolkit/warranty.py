"""Estimate expected warranty reserve from observed claim rates."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class WarrantyReserveReport:
    units_covered: int
    claim_rate_percent: float
    expected_claims: float
    reserve_per_claim: float
    expected_warranty_cost: float
    contingency_percent: float
    recommended_reserve: float

    def to_dict(self) -> dict[str, int | float]:
        return {name: getattr(self, name) for name in self.__dataclass_fields__}


def calculate_warranty_reserve(*, units_covered: int, claim_rate_percent: float,
    parts_cost_per_claim: float, labor_hours_per_claim: float = 0,
    labor_rate_per_hour: float = 0, shipping_per_claim: float = 0,
    contingency_percent: float = 0) -> WarrantyReserveReport:
    """Calculate expected-value warranty liability; claim count may be fractional."""
    if isinstance(units_covered, bool) or not isinstance(units_covered, int) or units_covered <= 0:
        raise ValueError("units_covered must be a positive integer.")
    vals = {}
    for name, value in (("claim_rate_percent", claim_rate_percent), ("parts_cost_per_claim", parts_cost_per_claim),
        ("labor_hours_per_claim", labor_hours_per_claim), ("labor_rate_per_hour", labor_rate_per_hour),
        ("shipping_per_claim", shipping_per_claim), ("contingency_percent", contingency_percent)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be finite and non-negative.")
        try: number = float(value)
        except (ValueError, OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
        if not math.isfinite(number) or number < 0: raise ValueError(f"{name} must be finite and non-negative.")
        vals[name] = number
    if vals["claim_rate_percent"] > 100 or vals["contingency_percent"] > 1000:
        raise ValueError("claim rate cannot exceed 100% and contingency cannot exceed 1000%.")
    claims = units_covered * vals["claim_rate_percent"] / 100
    per_claim = math.fsum((vals["parts_cost_per_claim"], vals["labor_hours_per_claim"] * vals["labor_rate_per_hour"], vals["shipping_per_claim"]))
    expected = claims * per_claim
    reserve = expected * (1 + vals["contingency_percent"] / 100)
    if not all(math.isfinite(x) for x in (claims, per_claim, expected, reserve)):
        raise ValueError("warranty reserve exceeds finite numeric range.")
    return WarrantyReserveReport(units_covered, vals["claim_rate_percent"], claims, per_claim,
                                 expected, vals["contingency_percent"], reserve)
