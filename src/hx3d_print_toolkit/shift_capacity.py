"""Shift-based printer and operator capacity assessment."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ShiftCapacityReport:
    days: int
    shifts_per_day: int
    printers: int
    operators: int
    scheduled_hours_per_printer: float
    productive_hours_per_printer: float
    total_printer_hours: float
    total_operator_hours: float
    demand_printer_hours: float
    demand_operator_hours: float
    printer_capacity_shortfall_hours: float
    operator_capacity_shortfall_hours: float
    limiting_resource: str
    feasible: bool

    def to_dict(self) -> dict[str, int | float | str | bool]:
        return {
            "days": self.days, "shifts_per_day": self.shifts_per_day,
            "printers": self.printers, "operators": self.operators,
            "scheduled_hours_per_printer": self.scheduled_hours_per_printer,
            "productive_hours_per_printer": self.productive_hours_per_printer,
            "total_printer_hours": self.total_printer_hours,
            "total_operator_hours": self.total_operator_hours,
            "demand_printer_hours": self.demand_printer_hours,
            "demand_operator_hours": self.demand_operator_hours,
            "printer_capacity_shortfall_hours": self.printer_capacity_shortfall_hours,
            "operator_capacity_shortfall_hours": self.operator_capacity_shortfall_hours,
            "limiting_resource": self.limiting_resource, "feasible": self.feasible,
        }


def _nonnegative(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be finite and non-negative.")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be finite and non-negative.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return result


def assess_shift_capacity(
    *, days: int, shifts_per_day: int, hours_per_shift: float,
    break_minutes_per_shift: float, printers: int, operators: int,
    maintenance_hours_per_printer: float = 0.0,
    demand_printer_hours: float, demand_operator_hours: float,
) -> ShiftCapacityReport:
    """Compare required machine and operator hours with the shift calendar."""
    for name, value in (("days", days), ("shifts_per_day", shifts_per_day),
                        ("printers", printers), ("operators", operators)):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer.")
    hours = _nonnegative("hours_per_shift", hours_per_shift)
    breaks = _nonnegative("break_minutes_per_shift", break_minutes_per_shift)
    maintenance = _nonnegative("maintenance_hours_per_printer", maintenance_hours_per_printer)
    machine_demand = _nonnegative("demand_printer_hours", demand_printer_hours)
    labor_demand = _nonnegative("demand_operator_hours", demand_operator_hours)
    if hours <= 0:
        raise ValueError("hours_per_shift must be greater than zero.")
    if breaks >= hours * 60:
        raise ValueError("break_minutes_per_shift must be less than shift length.")
    scheduled = days * shifts_per_day * hours
    productive = days * shifts_per_day * (hours - breaks / 60) - maintenance
    productive_each = max(0.0, productive)
    printer_total = productive_each * printers
    operator_total = days * shifts_per_day * (hours - breaks / 60) * operators
    printer_gap = max(0.0, machine_demand - printer_total)
    operator_gap = max(0.0, labor_demand - operator_total)
    if not all(math.isfinite(x) for x in (
        scheduled, productive_each, printer_total, operator_total, printer_gap, operator_gap,
    )):
        raise ValueError("shift capacity exceeds the finite numeric range.")
    limiting = "printers" if printer_gap > operator_gap else "operators" if operator_gap > printer_gap else "balanced"
    return ShiftCapacityReport(
        days, shifts_per_day, printers, operators, scheduled, productive_each,
        printer_total, operator_total, machine_demand, labor_demand, printer_gap,
        operator_gap, limiting, printer_gap == 0 and operator_gap == 0,
    )
