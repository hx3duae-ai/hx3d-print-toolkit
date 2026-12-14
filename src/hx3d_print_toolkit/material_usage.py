"""Summarize filament usage and spend by material or color across an order."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .order_materials import OrderMaterialAnalysis


@dataclass(frozen=True)
class MaterialUsageGroup:
    material_name: str
    product_names: tuple[str, ...]
    line_count: int
    filament_grams: float
    waste_grams: float
    total_grams: float
    material_cost: float
    effective_cost_per_kg: float | None

    def to_dict(self) -> dict[str, object]:
        return {
            "material_name": self.material_name, "product_names": list(self.product_names),
            "line_count": self.line_count, "filament_grams": self.filament_grams,
            "waste_grams": self.waste_grams, "total_grams": self.total_grams,
            "material_cost": self.material_cost, "effective_cost_per_kg": self.effective_cost_per_kg,
        }


@dataclass(frozen=True)
class MaterialUsageSummary:
    groups: tuple[MaterialUsageGroup, ...]
    total_material_cost: float
    total_filament_grams: float
    total_waste_grams: float

    def to_dict(self) -> dict[str, object]:
        return {
            "total_material_cost": self.total_material_cost,
            "total_filament_grams": self.total_filament_grams,
            "total_waste_grams": self.total_waste_grams,
            "groups": [group.to_dict() for group in self.groups],
        }


def summarize_order_materials_by_material(
    analysis: OrderMaterialAnalysis,
) -> MaterialUsageSummary:
    """Group an order's material lines by case-insensitive material/color name.

    The effective price per kg uses grams including each line's reported waste.
    This is a usage and cost summary, not a claim that differently named
    filaments are chemically or physically interchangeable.
    """
    if not isinstance(analysis, OrderMaterialAnalysis):
        raise ValueError("analysis must be an OrderMaterialAnalysis.")
    grouped: dict[str, dict[str, object]] = {}
    for line in analysis.lines:
        key = line.material_name.strip().casefold()
        if not key:
            raise ValueError("material names in the analysis cannot be empty.")
        group = grouped.setdefault(key, {
            "name": line.material_name.strip(), "products": set(), "count": 0,
            "filament": [], "waste": [], "total": [], "cost": [],
        })
        products = group["products"]
        assert isinstance(products, set)
        products.add(line.product_name)
        group["count"] = int(group["count"]) + 1
        for field, value in (
            ("filament", line.filament_grams), ("waste", line.waste_grams),
            ("total", line.total_grams), ("cost", line.material_cost),
        ):
            values = group[field]
            assert isinstance(values, list)
            values.append(value)

    groups = []
    for key, group in grouped.items():
        def total(field: str) -> float:
            values = group[field]
            assert isinstance(values, list)
            try:
                value = math.fsum(values)
            except OverflowError:
                raise ValueError("material usage totals exceed the finite numeric range.") from None
            if not math.isfinite(value):
                raise ValueError("material usage totals exceed the finite numeric range.")
            return value
        filament = total("filament")
        waste = total("waste")
        total_grams = total("total")
        cost = total("cost")
        name = group["name"]
        products = group["products"]
        assert isinstance(name, str) and isinstance(products, set)
        rate = None if total_grams == 0 else cost / total_grams * 1000
        if rate is not None and not math.isfinite(rate):
            raise ValueError("effective material price exceeds the finite numeric range.")
        groups.append(MaterialUsageGroup(
            name, tuple(sorted(products, key=str.casefold)), int(group["count"]),
            filament, waste, total_grams, cost, rate,
        ))
    groups.sort(key=lambda item: (-item.material_cost, item.material_name.casefold()))
    return MaterialUsageSummary(
        tuple(groups), analysis.total_material_cost,
        analysis.total_filament_grams, analysis.total_waste_grams,
    )
