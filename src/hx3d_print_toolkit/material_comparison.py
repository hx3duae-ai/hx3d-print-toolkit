"""Compare the material cost of a fixed filament requirement."""

from collections.abc import Iterable
from dataclasses import dataclass
import math

from .materials import FilamentMaterial, calculate_multi_material_cost


@dataclass(frozen=True)
class MaterialPriceProfile:
    name: str
    price_per_kg: float
    waste_percent: float = 0.0


@dataclass(frozen=True)
class MaterialOption:
    name: str
    price_per_kg: float
    waste_percent: float
    estimated_cost: float
    estimated_total_grams: float
    rank: int

    def to_dict(self) -> dict[str, str | int | float]:
        return {
            "name": self.name,
            "price_per_kg": self.price_per_kg,
            "waste_percent": self.waste_percent,
            "estimated_cost": self.estimated_cost,
            "estimated_total_grams": self.estimated_total_grams,
            "rank": self.rank,
        }


@dataclass(frozen=True)
class MaterialComparison:
    required_filament_grams: float
    options: tuple[MaterialOption, ...]
    cheapest_material: str
    lowest_cost: float
    highest_cost: float

    def to_dict(self) -> dict[str, object]:
        return {
            "required_filament_grams": self.required_filament_grams,
            "cheapest_material": self.cheapest_material,
            "lowest_cost": self.lowest_cost,
            "highest_cost": self.highest_cost,
            "options": [option.to_dict() for option in self.options],
        }


def compare_material_costs(
    filament_grams: float,
    materials: Iterable[MaterialPriceProfile],
) -> MaterialComparison:
    """Rank candidate materials for the same required filament mass.

    This compares material-only costs. It does not claim that materials are
    interchangeable: print temperature, strength, shrinkage, food/contact
    suitability, printer capability, and finish must be assessed separately.
    """
    if isinstance(filament_grams, bool) or not isinstance(filament_grams, (int, float)):
        raise ValueError("filament_grams must be a finite non-negative number.")
    try:
        grams = float(filament_grams)
    except (OverflowError, ValueError):
        raise ValueError("filament_grams must be a finite non-negative number.") from None
    if not math.isfinite(grams) or grams < 0:
        raise ValueError("filament_grams must be a finite non-negative number.")
    if isinstance(materials, (str, bytes)):
        raise ValueError("materials must be an iterable of MaterialPriceProfile values.")
    try:
        candidates = tuple(materials)
    except TypeError:
        raise ValueError("materials must be an iterable of MaterialPriceProfile values.") from None
    if not 2 <= len(candidates) <= 100:
        raise ValueError("Provide between 2 and 100 material options.")

    priced: list[tuple[str, float, float, float, float]] = []
    seen: set[str] = set()
    for index, candidate in enumerate(candidates):
        if not isinstance(candidate, MaterialPriceProfile):
            raise ValueError(f"materials[{index}] must be a MaterialPriceProfile.")
        name = candidate.name.strip() if isinstance(candidate.name, str) else ""
        if not name:
            raise ValueError(f"materials[{index}].name must not be empty.")
        key = name.casefold()
        if key in seen:
            raise ValueError("Material option names must be unique.")
        seen.add(key)
        report = calculate_multi_material_cost([
            FilamentMaterial(
                name=name,
                filament_grams=grams,
                price_per_kg=candidate.price_per_kg,
                waste_percent=candidate.waste_percent,
            )
        ])
        line = report.items[0]
        priced.append((name, line.price_per_kg, candidate.waste_percent,
                       line.material_cost, line.total_grams))

    priced.sort(key=lambda row: (row[3], row[0].casefold()))
    options = tuple(
        MaterialOption(name, price, waste, cost, total_grams, rank)
        for rank, (name, price, waste, cost, total_grams) in enumerate(priced, 1)
    )
    return MaterialComparison(
        required_filament_grams=grams,
        options=options,
        cheapest_material=options[0].name,
        lowest_cost=options[0].estimated_cost,
        highest_cost=options[-1].estimated_cost,
    )
