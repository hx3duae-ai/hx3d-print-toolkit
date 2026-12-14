"""Measure printer utilization, downtime, idle capacity, and energy consumption."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PrinterUtilizationInput:
    printer_name: str
    period_hours: float
    actual_print_hours: float
    maintenance_downtime_hours: float = 0.0
    power_watts: float = 0.0
    electricity_price_per_kwh: float = 0.0


@dataclass(frozen=True)
class PrinterUtilizationResult:
    printer_name: str
    period_hours: float
    maintenance_downtime_hours: float
    productive_capacity_hours: float
    actual_print_hours: float
    idle_hours: float
    capacity_overrun_hours: float
    utilization_percent: float | None
    calendar_utilization_percent: float
    energy_kwh: float
    electricity_cost: float
    over_capacity: bool

    def to_dict(self) -> dict[str, str | float | bool | None]:
        return {
            "printer_name": self.printer_name, "period_hours": self.period_hours,
            "maintenance_downtime_hours": self.maintenance_downtime_hours,
            "productive_capacity_hours": self.productive_capacity_hours,
            "actual_print_hours": self.actual_print_hours, "idle_hours": self.idle_hours,
            "capacity_overrun_hours": self.capacity_overrun_hours,
            "utilization_percent": self.utilization_percent,
            "calendar_utilization_percent": self.calendar_utilization_percent,
            "energy_kwh": self.energy_kwh, "electricity_cost": self.electricity_cost,
            "over_capacity": self.over_capacity,
        }


@dataclass(frozen=True)
class PrinterFleetUtilization:
    printers: tuple[PrinterUtilizationResult, ...]
    total_productive_capacity_hours: float
    total_print_hours: float
    total_idle_hours: float
    total_overrun_hours: float
    total_energy_kwh: float
    total_electricity_cost: float
    fleet_utilization_percent: float
    over_capacity_printers: int

    def to_dict(self) -> dict[str, object]:
        return {
            "total_productive_capacity_hours": self.total_productive_capacity_hours,
            "total_print_hours": self.total_print_hours, "total_idle_hours": self.total_idle_hours,
            "total_overrun_hours": self.total_overrun_hours, "total_energy_kwh": self.total_energy_kwh,
            "total_electricity_cost": self.total_electricity_cost,
            "fleet_utilization_percent": self.fleet_utilization_percent,
            "over_capacity_printers": self.over_capacity_printers,
            "printers": [printer.to_dict() for printer in self.printers],
        }


def _value(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be a finite non-negative number.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be a finite non-negative number.")
    return result


def analyze_printer_utilization(
    printers: tuple[PrinterUtilizationInput, ...] | list[PrinterUtilizationInput],
) -> PrinterFleetUtilization:
    """Analyze a common reporting period for each printer.

    Utilization is print hours divided by period hours after maintenance
    downtime. Hours beyond this capacity are exposed as overrun rather than
    silently clamped. No shift, queue, repair, or sensor data is inferred.
    """
    if isinstance(printers, (str, bytes)):
        raise ValueError("printers must be an iterable of PrinterUtilizationInput.")
    try:
        entries = tuple(printers)
    except TypeError:
        raise ValueError("printers must be an iterable of PrinterUtilizationInput.") from None
    if not entries:
        raise ValueError("at least one printer is required.")
    if len(entries) > 100:
        raise ValueError("no more than 100 printers are supported.")

    names: set[str] = set()
    results: list[PrinterUtilizationResult] = []
    for index, printer in enumerate(entries):
        if not isinstance(printer, PrinterUtilizationInput):
            raise ValueError(f"printers[{index}] must be a PrinterUtilizationInput.")
        if not isinstance(printer.printer_name, str) or not printer.printer_name.strip():
            raise ValueError(f"printers[{index}].printer_name must not be empty.")
        name = printer.printer_name.strip()
        key = name.casefold()
        if key in names:
            raise ValueError("printer names must be unique.")
        names.add(key)

        period = _value("period_hours", printer.period_hours)
        runtime = _value("actual_print_hours", printer.actual_print_hours)
        downtime = _value("maintenance_downtime_hours", printer.maintenance_downtime_hours)
        watts = _value("power_watts", printer.power_watts)
        tariff = _value("electricity_price_per_kwh", printer.electricity_price_per_kwh)
        if period <= 0:
            raise ValueError("period_hours must be greater than zero.")
        if downtime > period:
            raise ValueError("maintenance_downtime_hours cannot exceed period_hours.")
        capacity = period - downtime
        utilization = None if capacity == 0 else runtime / capacity * 100
        calendar = runtime / period * 100
        idle = max(0.0, capacity - runtime)
        overrun = max(0.0, runtime - capacity)
        energy = runtime * watts / 1000
        electricity = energy * tariff
        if not all(math.isfinite(x) for x in (calendar, idle, overrun, energy, electricity)):
            raise ValueError("printer utilization result exceeds the finite numeric range.")
        if utilization is not None and not math.isfinite(utilization):
            raise ValueError("printer utilization percentage exceeds the finite numeric range.")
        results.append(PrinterUtilizationResult(
            name, period, downtime, capacity, runtime, idle, overrun,
            utilization, calendar, energy, electricity, overrun > 0,
        ))

    def total(field: str) -> float:
        try:
            value = math.fsum(getattr(item, field) for item in results)
        except OverflowError:
            raise ValueError("fleet totals exceed the finite numeric range.") from None
        if not math.isfinite(value):
            raise ValueError("fleet totals exceed the finite numeric range.")
        return value

    capacity_total = total("productive_capacity_hours")
    runtime_total = total("actual_print_hours")
    utilization_total = 0.0 if capacity_total == 0 else runtime_total / capacity_total * 100
    if not math.isfinite(utilization_total):
        raise ValueError("fleet utilization exceeds the finite numeric range.")
    return PrinterFleetUtilization(
        tuple(sorted(results, key=lambda x: (-x.actual_print_hours, x.printer_name.casefold()))),
        capacity_total, runtime_total, total("idle_hours"), total("capacity_overrun_hours"),
        total("energy_kwh"), total("electricity_cost"), utilization_total,
        sum(1 for item in results if item.over_capacity),
    )
