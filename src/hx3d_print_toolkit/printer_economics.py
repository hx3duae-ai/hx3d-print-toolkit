"""Compare the estimated profitability of the same print job across printers."""
from __future__ import annotations

from dataclasses import dataclass
import math


def _number(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be a finite non-negative number.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be a finite non-negative number.")
    return result


def _sum(name: str, *values: float) -> float:
    try:
        result = math.fsum(values)
    except OverflowError:
        raise ValueError(f"{name} exceeds the finite numeric range.") from None
    if not math.isfinite(result):
        raise ValueError(f"{name} exceeds the finite numeric range.")
    return result


@dataclass(frozen=True)
class PrinterProfitabilityProfile:
    name: str
    power_watts: float
    electricity_price_per_kwh: float
    machine_cost_per_hour: float = 0.0


@dataclass(frozen=True)
class PrinterProfitabilityJob:
    revenue: float
    print_hours: float
    material_cost: float
    labor_cost: float = 0.0
    other_costs: float = 0.0
    payment_fee_percent: float = 0.0


@dataclass(frozen=True)
class PrinterProfitabilityResult:
    printer_name: str
    energy_kwh: float
    electricity_cost: float
    machine_cost: float
    material_cost: float
    labor_cost: float
    other_costs: float
    payment_fee: float
    total_cost: float
    revenue: float
    profit: float
    profit_margin_percent: float
    profit_per_print_hour: float

    def to_dict(self) -> dict[str, str | float]:
        return {
            "printer_name": self.printer_name, "energy_kwh": self.energy_kwh,
            "electricity_cost": self.electricity_cost, "machine_cost": self.machine_cost,
            "material_cost": self.material_cost, "labor_cost": self.labor_cost,
            "other_costs": self.other_costs, "payment_fee": self.payment_fee,
            "total_cost": self.total_cost, "revenue": self.revenue,
            "profit": self.profit, "profit_margin_percent": self.profit_margin_percent,
            "profit_per_print_hour": self.profit_per_print_hour,
        }


@dataclass(frozen=True)
class PrinterProfitabilityComparison:
    results: tuple[PrinterProfitabilityResult, ...]
    best_printer_name: str
    best_profit: float
    job_hours: float

    def to_dict(self) -> dict[str, object]:
        return {
            "best_printer_name": self.best_printer_name, "best_profit": self.best_profit,
            "job_hours": self.job_hours, "results": [x.to_dict() for x in self.results],
        }


def compare_printer_profitability(
    *, job: PrinterProfitabilityJob,
    printers: tuple[PrinterProfitabilityProfile, ...] | list[PrinterProfitabilityProfile],
) -> PrinterProfitabilityComparison:
    """Rank printers by estimated profit for one identical job and selling price.

    Machine cost per hour must include depreciation and maintenance but exclude
    electricity. Taxes, downtime, repairs, and printer compatibility are not inferred.
    """
    if not isinstance(job, PrinterProfitabilityJob):
        raise ValueError("job must be a PrinterProfitabilityJob.")
    revenue = _number("job.revenue", job.revenue)
    hours = _number("job.print_hours", job.print_hours)
    if hours <= 0:
        raise ValueError("job.print_hours must be greater than zero.")
    material = _number("job.material_cost", job.material_cost)
    labor = _number("job.labor_cost", job.labor_cost)
    other = _number("job.other_costs", job.other_costs)
    fee_percent = _number("job.payment_fee_percent", job.payment_fee_percent)
    if fee_percent > 100:
        raise ValueError("job.payment_fee_percent cannot exceed 100.")

    if isinstance(printers, (str, bytes)):
        raise ValueError("printers must be an iterable of PrinterProfitabilityProfile.")
    try:
        profiles = tuple(printers)
    except TypeError:
        raise ValueError("printers must be an iterable of PrinterProfitabilityProfile.") from None
    if not profiles:
        raise ValueError("at least one printer profile is required.")
    if len(profiles) > 100:
        raise ValueError("no more than 100 printer profiles are supported.")

    names: set[str] = set()
    results: list[PrinterProfitabilityResult] = []
    for index, profile in enumerate(profiles):
        if not isinstance(profile, PrinterProfitabilityProfile):
            raise ValueError(f"printers[{index}] must be a PrinterProfitabilityProfile.")
        if not isinstance(profile.name, str) or not profile.name.strip():
            raise ValueError(f"printers[{index}].name must not be empty.")
        name = profile.name.strip()
        key = name.casefold()
        if key in names:
            raise ValueError("printer names must be unique.")
        names.add(key)

        watts = _number(f"printers[{index}].power_watts", profile.power_watts)
        tariff = _number(f"printers[{index}].electricity_price_per_kwh", profile.electricity_price_per_kwh)
        machine_rate = _number(f"printers[{index}].machine_cost_per_hour", profile.machine_cost_per_hour)
        energy = hours * watts / 1000
        electricity = energy * tariff
        machine = hours * machine_rate
        payment = revenue * fee_percent / 100
        total = _sum("total printer job cost", material, labor, other, electricity, machine, payment)
        profit = revenue - total
        margin = 0.0 if revenue == 0 else profit / revenue * 100
        per_hour = profit / hours
        if not all(math.isfinite(x) for x in (energy, electricity, machine, payment, profit, margin, per_hour)):
            raise ValueError("printer profitability result exceeds the finite numeric range.")
        results.append(PrinterProfitabilityResult(
            name, energy, electricity, machine, material, labor, other, payment,
            total, revenue, profit, margin, per_hour,
        ))

    results.sort(key=lambda item: (-item.profit, item.total_cost, item.printer_name.casefold()))
    best = results[0]
    return PrinterProfitabilityComparison(tuple(results), best.printer_name, best.profit, hours)
