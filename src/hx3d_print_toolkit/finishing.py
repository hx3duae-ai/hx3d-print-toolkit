"""Estimate post-processing labor and consumable costs by production batch."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class FinishingStep:
    name: str
    minutes_per_unit: float
    labor_rate_per_hour: float
    setup_minutes_per_batch: float = 0.0
    consumables_per_unit: float = 0.0
    consumables_per_batch: float = 0.0


@dataclass(frozen=True)
class FinishingStepResult:
    name: str
    total_labor_hours: float
    labor_cost: float
    consumables_cost: float
    total_cost: float
    cost_per_unit: float

    def to_dict(self) -> dict[str, str | float]:
        return {
            "name": self.name, "total_labor_hours": self.total_labor_hours,
            "labor_cost": self.labor_cost, "consumables_cost": self.consumables_cost,
            "total_cost": self.total_cost, "cost_per_unit": self.cost_per_unit,
        }


@dataclass(frozen=True)
class FinishingCostReport:
    quantity: int
    steps: tuple[FinishingStepResult, ...]
    total_labor_hours: float
    total_labor_cost: float
    total_consumables_cost: float
    total_cost: float
    cost_per_unit: float

    def to_dict(self) -> dict[str, object]:
        return {
            "quantity": self.quantity, "total_labor_hours": self.total_labor_hours,
            "total_labor_cost": self.total_labor_cost,
            "total_consumables_cost": self.total_consumables_cost,
            "total_cost": self.total_cost, "cost_per_unit": self.cost_per_unit,
            "steps": [step.to_dict() for step in self.steps],
        }


def _amount(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be a finite non-negative number.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be a finite non-negative number.")
    return result


def calculate_finishing_cost(
    *, quantity: int, steps: tuple[FinishingStep, ...] | list[FinishingStep],
) -> FinishingCostReport:
    """Cost sanding, cleaning, assembly, painting, packaging prep, or other steps."""
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("quantity must be a positive integer.")
    if isinstance(steps, (str, bytes)):
        raise ValueError("steps must be an iterable of FinishingStep.")
    try:
        entries = tuple(steps)
    except TypeError:
        raise ValueError("steps must be an iterable of FinishingStep.") from None
    if not entries or len(entries) > 500:
        raise ValueError("between 1 and 500 finishing steps are required.")
    names: set[str] = set()
    results = []
    for index, step in enumerate(entries):
        if not isinstance(step, FinishingStep):
            raise ValueError(f"steps[{index}] must be a FinishingStep.")
        if not isinstance(step.name, str) or not step.name.strip():
            raise ValueError(f"steps[{index}].name must not be empty.")
        name = step.name.strip()
        if name.casefold() in names:
            raise ValueError("finishing step names must be unique.")
        names.add(name.casefold())
        per_unit = _amount("minutes_per_unit", step.minutes_per_unit)
        rate = _amount("labor_rate_per_hour", step.labor_rate_per_hour)
        setup = _amount("setup_minutes_per_batch", step.setup_minutes_per_batch)
        consumable_unit = _amount("consumables_per_unit", step.consumables_per_unit)
        consumable_batch = _amount("consumables_per_batch", step.consumables_per_batch)
        labor_hours = (per_unit * quantity + setup) / 60
        labor_cost = labor_hours * rate
        consumables = consumable_unit * quantity + consumable_batch
        total = math.fsum((labor_cost, consumables))
        if not all(math.isfinite(x) for x in (labor_hours, labor_cost, consumables, total)):
            raise ValueError("finishing cost exceeds the finite numeric range.")
        results.append(FinishingStepResult(
            name, labor_hours, labor_cost, consumables, total, total / quantity,
        ))
    def total(field: str) -> float:
        try:
            result = math.fsum(getattr(step, field) for step in results)
        except OverflowError:
            raise ValueError("finishing totals exceed the finite numeric range.") from None
        if not math.isfinite(result):
            raise ValueError("finishing totals exceed the finite numeric range.")
        return result
    labor_hours = total("total_labor_hours")
    labor_cost = total("labor_cost")
    consumables = total("consumables_cost")
    cost = total("total_cost")
    return FinishingCostReport(quantity, tuple(results), labor_hours, labor_cost,
                               consumables, cost, cost / quantity)
