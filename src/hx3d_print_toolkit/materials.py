"""Multi-material filament cost calculations for 3D printing."""

from dataclasses import dataclass
import math
from collections.abc import Iterable


@dataclass(frozen=True)
class FilamentMaterial:
    """A single material/color used in one print job."""

    name: str
    filament_grams: float
    price_per_kg: float
    waste_percent: float = 0


@dataclass(frozen=True)
class MaterialCostLine:
    name: str
    filament_grams: float
    waste_grams: float
    total_grams: float
    price_per_kg: float
    material_cost: float


@dataclass(frozen=True)
class MultiMaterialCostBreakdown:
    items: tuple[MaterialCostLine, ...]
    filament_grams: float
    waste_grams: float
    total_filament_grams: float
    total_material_cost: float

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-friendly report for all material lines."""
        return {
            "items": [
                {
                    "name": item.name,
                    "filament_grams": item.filament_grams,
                    "waste_grams": item.waste_grams,
                    "total_grams": item.total_grams,
                    "price_per_kg": item.price_per_kg,
                    "material_cost": item.material_cost,
                }
                for item in self.items
            ],
            "filament_grams": self.filament_grams,
            "waste_grams": self.waste_grams,
            "total_filament_grams": self.total_filament_grams,
            "total_material_cost": self.total_material_cost,
        }


def _validate_non_negative(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number.")

    try:
        number = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be a finite number.") from None

    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative.")

    return number


def _checked(name: str, value: float) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} is too large to calculate safely.")
    return value


def _safe_sum(name: str, values: Iterable[float]) -> float:
    try:
        result = math.fsum(values)
    except OverflowError:
        raise ValueError(f"{name} is too large to calculate safely.") from None
    return _checked(name, result)


def calculate_multi_material_cost(
    materials: Iterable[FilamentMaterial],
) -> MultiMaterialCostBreakdown:
    """Calculate filament use and cost for multiple materials or colors.

    Each material entry describes the amount consumed by the complete print
    job. Waste is an extra percentage on top of that entry's filament grams.
    """
    if isinstance(materials, (str, bytes)):
        raise ValueError("materials must be an iterable of FilamentMaterial.")

    try:
        material_inputs = tuple(materials)
    except TypeError:
        raise ValueError("materials must be an iterable of FilamentMaterial.") from None

    if not material_inputs:
        raise ValueError("at least one filament material is required.")

    lines: list[MaterialCostLine] = []
    for index, material in enumerate(material_inputs):
        if not isinstance(material, FilamentMaterial):
            raise ValueError(
                f"materials[{index}] must be a FilamentMaterial instance."
            )
        if not isinstance(material.name, str) or not material.name.strip():
            raise ValueError(f"materials[{index}].name must not be empty.")

        grams = _validate_non_negative(
            f"materials[{index}].filament_grams", material.filament_grams
        )
        price = _validate_non_negative(
            f"materials[{index}].price_per_kg", material.price_per_kg
        )
        waste_percent = _validate_non_negative(
            f"materials[{index}].waste_percent", material.waste_percent
        )

        waste = _checked(
            f"materials[{index}].waste_grams",
            grams * waste_percent / 100,
        )
        total_grams = _safe_sum(
            f"materials[{index}].total_grams", (grams, waste)
        )
        cost = _checked(
            f"materials[{index}].material_cost",
            total_grams / 1000 * price,
        )

        lines.append(
            MaterialCostLine(
                name=material.name.strip(),
                filament_grams=grams,
                waste_grams=waste,
                total_grams=total_grams,
                price_per_kg=price,
                material_cost=cost,
            )
        )

    base_total = _safe_sum(
        "filament_grams", (line.filament_grams for line in lines)
    )
    waste_total = _safe_sum(
        "waste_grams", (line.waste_grams for line in lines)
    )
    total_grams = _safe_sum("total_filament_grams", (base_total, waste_total))
    material_cost = _safe_sum(
        "total_material_cost", (line.material_cost for line in lines)
    )

    return MultiMaterialCostBreakdown(
        items=tuple(lines),
        filament_grams=base_total,
        waste_grams=waste_total,
        total_filament_grams=total_grams,
        total_material_cost=material_cost,
    )
