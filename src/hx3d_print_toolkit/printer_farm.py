"""Operating-cost allocation across multiple 3D printers."""
from __future__ import annotations

from dataclasses import dataclass
import math


def _valid(name: str, value: float, *, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} must be finite.") from None
    if not math.isfinite(result) or result < 0 or (positive and result <= 0):
        qualifier = "positive" if positive else "non-negative"
        raise ValueError(f"{name} must be finite and {qualifier}.")
    return result


@dataclass(frozen=True)
class PrinterFarmProfile:
    name: str
    available_hours: float
    machine_cost_per_hour: float = 0.0
    power_watts: float = 0.0
    electricity_price_per_kwh: float = 0.0


@dataclass(frozen=True)
class PrinterFarmAllocation:
    printer_name: str
    assigned_hours: float
    machine_cost: float
    electricity_cost: float
    total_operating_cost: float


@dataclass(frozen=True)
class PrinterFarmPlan:
    requested_hours: float
    allocated_hours: float
    unallocated_hours: float
    total_machine_cost: float
    total_electricity_cost: float
    total_operating_cost: float
    allocations: tuple[PrinterFarmAllocation, ...]
    fully_allocated: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "requested_hours": self.requested_hours,
            "allocated_hours": self.allocated_hours,
            "unallocated_hours": self.unallocated_hours,
            "total_machine_cost": self.total_machine_cost,
            "total_electricity_cost": self.total_electricity_cost,
            "total_operating_cost": self.total_operating_cost,
            "fully_allocated": self.fully_allocated,
            "allocations": [
                {
                    "printer_name": x.printer_name,
                    "assigned_hours": x.assigned_hours,
                    "machine_cost": x.machine_cost,
                    "electricity_cost": x.electricity_cost,
                    "total_operating_cost": x.total_operating_cost,
                } for x in self.allocations
            ],
        }


def allocate_print_hours(
    *, required_hours: float, printers: tuple[PrinterFarmProfile, ...] | list[PrinterFarmProfile]
) -> PrinterFarmPlan:
    """Allocate requested printer-hours to the lowest-cost available profiles.

    This is a cost-first capacity allocation estimate. It does not check
    physical printer compatibility, queue sequence, shifts, or job splitting
    constraints. Each profile's electricity cost is derived from watts and
    the supplied tariff; machine_cost_per_hour must exclude electricity.
    """
    required = _valid("required_hours", required_hours)
    if isinstance(printers, (str, bytes)):
        raise ValueError("printers must be a non-empty iterable of PrinterFarmProfile.")
    try:
        profiles = tuple(printers)
    except TypeError:
        raise ValueError("printers must be a non-empty iterable of PrinterFarmProfile.") from None
    if not profiles:
        raise ValueError("at least one printer profile is required.")
    if len(profiles) > 100:
        raise ValueError("no more than 100 printer profiles are supported.")
    seen: set[str] = set()
    prepared = []
    for i, profile in enumerate(profiles):
        if not isinstance(profile, PrinterFarmProfile):
            raise ValueError(f"printers[{i}] must be a PrinterFarmProfile.")
        if not isinstance(profile.name, str) or not profile.name.strip():
            raise ValueError(f"printers[{i}].name must not be empty.")
        key = profile.name.strip().casefold()
        if key in seen:
            raise ValueError("printer names must be unique.")
        seen.add(key)
        capacity = _valid(f"printers[{i}].available_hours", profile.available_hours)
        machine = _valid(f"printers[{i}].machine_cost_per_hour", profile.machine_cost_per_hour)
        watts = _valid(f"printers[{i}].power_watts", profile.power_watts)
        tariff = _valid(f"printers[{i}].electricity_price_per_kwh", profile.electricity_price_per_kwh)
        hourly_electricity = watts / 1000 * tariff
        hourly_total = machine + hourly_electricity
        if not math.isfinite(hourly_total):
            raise ValueError("printer hourly operating cost is too large.")
        prepared.append((hourly_total, profile.name.strip(), capacity, machine, hourly_electricity))
    prepared.sort(key=lambda row: (row[0], row[1].casefold()))

    remaining = required
    allocations = []
    machine_total = 0.0
    electricity_total = 0.0
    for hourly_total, name, capacity, machine_rate, electricity_rate in prepared:
        if remaining <= 0:
            break
        hours = min(remaining, capacity)
        machine_cost = hours * machine_rate
        electricity_cost = hours * electricity_rate
        total = machine_cost + electricity_cost
        if not all(math.isfinite(x) for x in (hours, machine_cost, electricity_cost, total)):
            raise ValueError("printer allocation cost is too large.")
        allocations.append(PrinterFarmAllocation(name, hours, machine_cost, electricity_cost, total))
        machine_total += machine_cost
        electricity_total += electricity_cost
        remaining -= hours
    allocated = required - remaining
    total_cost = machine_total + electricity_total
    if not all(math.isfinite(x) for x in (allocated, remaining, machine_total, electricity_total, total_cost)):
        raise ValueError("printer farm plan is too large to calculate safely.")
    return PrinterFarmPlan(
        requested_hours=required, allocated_hours=allocated,
        unallocated_hours=remaining, total_machine_cost=machine_total,
        total_electricity_cost=electricity_total, total_operating_cost=total_cost,
        allocations=tuple(allocations), fully_allocated=remaining <= 1e-12,
    )
