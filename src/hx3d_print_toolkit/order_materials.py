"""Aggregate per-product, per-material consumption and cost inside an order."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .materials import MultiMaterialCostBreakdown


@dataclass(frozen=True)
class OrderMaterialLine:
    product_name: str
    material_name: str
    filament_grams: float
    waste_grams: float
    total_grams: float
    material_cost: float


@dataclass(frozen=True)
class OrderMaterialAnalysis:
    lines: tuple[OrderMaterialLine, ...]
    total_filament_grams: float
    total_waste_grams: float
    total_material_cost: float

    def to_dict(self) -> dict[str, object]:
        return {
            "lines": [{"product_name": x.product_name, "material_name": x.material_name,
                       "filament_grams": x.filament_grams, "waste_grams": x.waste_grams,
                       "total_grams": x.total_grams, "material_cost": x.material_cost}
                      for x in self.lines],
            "total_filament_grams": self.total_filament_grams,
            "total_waste_grams": self.total_waste_grams,
            "total_material_cost": self.total_material_cost,
        }


def analyze_order_materials(
    products: dict[str, MultiMaterialCostBreakdown],
) -> OrderMaterialAnalysis:
    """Combine existing multi-material breakdowns without recalculating material prices."""
    if not isinstance(products, dict) or not products:
        raise ValueError("products must be a non-empty mapping of product names to material reports.")
    lines = []
    for name, report in products.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("product names must be non-empty strings.")
        if not isinstance(report, MultiMaterialCostBreakdown):
            raise ValueError(f"products[{name!r}] must be a MultiMaterialCostBreakdown.")
        for item in report.items:
            lines.append(OrderMaterialLine(name.strip(), item.name, item.filament_grams,
                                           item.waste_grams, item.total_grams, item.material_cost))
    def total(field: str) -> float:
        result = math.fsum(getattr(line, field) for line in lines)
        if not math.isfinite(result):
            raise ValueError("order material totals exceed the finite numeric range.")
        return result
    return OrderMaterialAnalysis(tuple(lines), total("filament_grams"), total("waste_grams"),
                                 total("material_cost"))
