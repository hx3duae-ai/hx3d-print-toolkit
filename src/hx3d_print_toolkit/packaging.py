"""Batch packaging material and labor cost estimation."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PackagingComponent:
    name: str
    units_per_package: float
    unit_cost: float
    waste_percent: float = 0.0


@dataclass(frozen=True)
class PackagingCostLine:
    name: str
    required_units: float
    waste_units: float
    total_units: float
    unit_cost: float
    total_cost: float


@dataclass(frozen=True)
class PackagingCostReport:
    order_quantity: int
    package_count: int
    components: tuple[PackagingCostLine, ...]
    material_cost: float
    packing_labor_minutes: float
    packing_labor_cost: float
    total_packaging_cost: float
    cost_per_order: float

    def to_dict(self) -> dict[str, object]:
        return {
            "order_quantity": self.order_quantity, "package_count": self.package_count,
            "material_cost": self.material_cost,
            "packing_labor_minutes": self.packing_labor_minutes,
            "packing_labor_cost": self.packing_labor_cost,
            "total_packaging_cost": self.total_packaging_cost,
            "cost_per_order": self.cost_per_order,
            "components": [
                {"name": x.name, "required_units": x.required_units,
                 "waste_units": x.waste_units, "total_units": x.total_units,
                 "unit_cost": x.unit_cost, "total_cost": x.total_cost}
                for x in self.components
            ],
        }


def _number(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be finite and non-negative.")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be finite and non-negative.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return result


def calculate_packaging_cost(
    *, order_quantity: int, packages_per_order: int = 1,
    components: tuple[PackagingComponent, ...] | list[PackagingComponent],
    packing_minutes_per_package: float = 0.0,
    labor_rate_per_hour: float = 0.0,
) -> PackagingCostReport:
    """Calculate boxes, inserts, labels, tape, protection, and packing labor."""
    for name, value in (("order_quantity", order_quantity), ("packages_per_order", packages_per_order)):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer.")
    if isinstance(components, (str, bytes)):
        raise ValueError("components must be an iterable of PackagingComponent.")
    try:
        entries = tuple(components)
    except TypeError:
        raise ValueError("components must be an iterable of PackagingComponent.") from None
    if not entries or len(entries) > 500:
        raise ValueError("between 1 and 500 packaging components are required.")
    package_count = order_quantity * packages_per_order
    if package_count > 10**12:
        raise ValueError("package count is too large.")
    names: set[str] = set()
    lines = []
    for index, component in enumerate(entries):
        if not isinstance(component, PackagingComponent):
            raise ValueError(f"components[{index}] must be a PackagingComponent.")
        if not isinstance(component.name, str) or not component.name.strip():
            raise ValueError("component names must not be empty.")
        name = component.name.strip()
        if name.casefold() in names:
            raise ValueError("packaging component names must be unique.")
        names.add(name.casefold())
        per_package = _number("units_per_package", component.units_per_package)
        unit_cost = _number("unit_cost", component.unit_cost)
        waste_percent = _number("waste_percent", component.waste_percent)
        if per_package <= 0:
            raise ValueError("units_per_package must be greater than zero.")
        required = per_package * package_count
        waste = required * waste_percent / 100
        total_units = required + waste
        total_cost = total_units * unit_cost
        if not all(math.isfinite(x) for x in (required, waste, total_units, total_cost)):
            raise ValueError("packaging component total exceeds the finite numeric range.")
        lines.append(PackagingCostLine(name, required, waste, total_units, unit_cost, total_cost))
    try:
        materials_cost = math.fsum(line.total_cost for line in lines)
    except OverflowError:
        raise ValueError("packaging material cost exceeds the finite numeric range.") from None
    minutes = _number("packing_minutes_per_package", packing_minutes_per_package) * package_count
    rate = _number("labor_rate_per_hour", labor_rate_per_hour)
    labor_cost = minutes / 60 * rate
    total = math.fsum((materials_cost, labor_cost))
    if not all(math.isfinite(x) for x in (materials_cost, minutes, labor_cost, total)):
        raise ValueError("packaging totals exceed the finite numeric range.")
    return PackagingCostReport(
        order_quantity, package_count, tuple(lines), materials_cost, minutes,
        labor_cost, total, total / order_quantity,
    )
