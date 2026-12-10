"""Capacity-aware production batch planning for print farms and small shops."""

from dataclasses import dataclass
import math


def _non_negative(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number.")
    try:
        number = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be finite and non-negative.") from None
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return number


def _positive_int(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    return value


@dataclass(frozen=True)
class BatchPlan:
    requested_items: int
    items_per_plate: int
    printers_available: int
    plates_required: int
    parallel_cycles: int
    print_hours_per_cycle: float
    setup_hours_per_cycle: float
    total_estimated_hours: float
    failure_reserve_percent: float
    planned_items_with_reserve: int
    working_hours_per_day: float | None
    estimated_working_days: float | None

    def to_dict(self) -> dict[str, int | float | None]:
        return {
            "requested_items": self.requested_items,
            "items_per_plate": self.items_per_plate,
            "printers_available": self.printers_available,
            "plates_required": self.plates_required,
            "parallel_cycles": self.parallel_cycles,
            "print_hours_per_cycle": self.print_hours_per_cycle,
            "setup_hours_per_cycle": self.setup_hours_per_cycle,
            "total_estimated_hours": self.total_estimated_hours,
            "failure_reserve_percent": self.failure_reserve_percent,
            "planned_items_with_reserve": self.planned_items_with_reserve,
            "working_hours_per_day": self.working_hours_per_day,
            "estimated_working_days": self.estimated_working_days,
        }


def plan_production_batch(
    *,
    requested_items: int,
    items_per_plate: int,
    print_hours_per_plate: float,
    printers_available: int = 1,
    setup_hours_per_cycle: float = 0,
    failure_reserve_percent: float = 0,
    working_hours_per_day: float | None = None,
) -> BatchPlan:
    """Estimate plate count, parallel cycles, and elapsed printer-hours.

    All printers are assumed to run the same plate duration in parallel.
    Setup time is added once per parallel cycle. This is a capacity estimate,
    not a scheduler: it does not account for operator shifts, maintenance,
    printer-specific speed, material changes, queueing, or staggered starts.
    Failure reserve increases the planned item count before plate rounding.
    """
    quantity = _positive_int("requested_items", requested_items)
    capacity = _positive_int("items_per_plate", items_per_plate)
    printers = _positive_int("printers_available", printers_available)
    duration = _non_negative("print_hours_per_plate", print_hours_per_plate)
    setup = _non_negative("setup_hours_per_cycle", setup_hours_per_cycle)
    reserve = _non_negative("failure_reserve_percent", failure_reserve_percent)
    if reserve > 1000:
        raise ValueError("failure_reserve_percent must not exceed 1000.")
    hours_per_day = None
    if working_hours_per_day is not None:
        hours_per_day = _non_negative("working_hours_per_day", working_hours_per_day)
        if hours_per_day <= 0:
            raise ValueError("working_hours_per_day must be greater than zero.")

    try:
        planned_value = quantity * (1 + reserve / 100)
        if not math.isfinite(planned_value):
            raise OverflowError
        planned = math.ceil(planned_value)
    except OverflowError:
        raise ValueError("planned item count is too large to calculate safely.") from None
    plates = math.ceil(planned / capacity)
    cycles = math.ceil(plates / printers)
    total_hours = cycles * (duration + setup)
    if not math.isfinite(total_hours):
        raise ValueError("total_estimated_hours is too large to calculate safely.")
    days = None if hours_per_day is None else total_hours / hours_per_day
    if days is not None and not math.isfinite(days):
        raise ValueError("estimated_working_days is too large to calculate safely.")

    return BatchPlan(
        requested_items=quantity,
        items_per_plate=capacity,
        printers_available=printers,
        plates_required=plates,
        parallel_cycles=cycles,
        print_hours_per_cycle=duration,
        setup_hours_per_cycle=setup,
        total_estimated_hours=total_hours,
        failure_reserve_percent=reserve,
        planned_items_with_reserve=planned,
        working_hours_per_day=hours_per_day,
        estimated_working_days=days,
    )
