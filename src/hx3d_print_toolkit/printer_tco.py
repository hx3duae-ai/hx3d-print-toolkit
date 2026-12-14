"""Printer total-cost-of-ownership estimates over a caller-defined horizon."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PrinterOwnershipProfile:
    name: str
    purchase_price: float
    resale_value_after_period: float
    period_years: float
    annual_maintenance_cost: float
    annual_print_hours: float
    power_watts: float
    electricity_price_per_kwh: float
    annual_other_fixed_costs: float = 0.0


@dataclass(frozen=True)
class PrinterOwnershipResult:
    name: str
    acquisition_cost: float
    resale_value_credit: float
    maintenance_cost: float
    electricity_kwh: float
    electricity_cost: float
    other_fixed_costs: float
    total_ownership_cost: float
    total_print_hours: float
    cost_per_print_hour: float | None

    def to_dict(self) -> dict[str, str | float | None]:
        return {
            "name": self.name, "acquisition_cost": self.acquisition_cost,
            "resale_value_credit": self.resale_value_credit,
            "maintenance_cost": self.maintenance_cost, "electricity_kwh": self.electricity_kwh,
            "electricity_cost": self.electricity_cost, "other_fixed_costs": self.other_fixed_costs,
            "total_ownership_cost": self.total_ownership_cost,
            "total_print_hours": self.total_print_hours,
            "cost_per_print_hour": self.cost_per_print_hour,
        }


@dataclass(frozen=True)
class PrinterOwnershipComparison:
    results: tuple[PrinterOwnershipResult, ...]
    lowest_cost_printer: str
    currency_code: str

    def to_dict(self) -> dict[str, object]:
        return {
            "lowest_cost_printer": self.lowest_cost_printer,
            "currency_code": self.currency_code,
            "results": [result.to_dict() for result in self.results],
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


def compare_printer_ownership_costs(
    profiles: tuple[PrinterOwnershipProfile, ...] | list[PrinterOwnershipProfile],
    *, currency_code: str = "AED",
) -> PrinterOwnershipComparison:
    """Compare purchase + horizon maintenance/energy + resale credit by print hour.

    resale_value_after_period is a forecast supplied by the caller for the end
    of the comparison period. No depreciation schedule, financing, tax, or
    residual value is inferred.
    """
    from .currencies import get_currency
    currency = get_currency(currency_code).code
    if isinstance(profiles, (str, bytes)):
        raise ValueError("profiles must be an iterable of PrinterOwnershipProfile.")
    try:
        entries = tuple(profiles)
    except TypeError:
        raise ValueError("profiles must be an iterable of PrinterOwnershipProfile.") from None
    if not entries or len(entries) > 100:
        raise ValueError("between 1 and 100 printer profiles are required.")
    names: set[str] = set()
    results = []
    for index, profile in enumerate(entries):
        if not isinstance(profile, PrinterOwnershipProfile):
            raise ValueError(f"profiles[{index}] must be a PrinterOwnershipProfile.")
        if not isinstance(profile.name, str) or not profile.name.strip():
            raise ValueError("printer names must not be empty.")
        name = profile.name.strip()
        if name.casefold() in names:
            raise ValueError("printer names must be unique.")
        names.add(name.casefold())
        price = _nonnegative("purchase_price", profile.purchase_price)
        resale = _nonnegative("resale_value_after_period", profile.resale_value_after_period)
        years = _nonnegative("period_years", profile.period_years)
        maintenance_rate = _nonnegative("annual_maintenance_cost", profile.annual_maintenance_cost)
        annual_hours = _nonnegative("annual_print_hours", profile.annual_print_hours)
        watts = _nonnegative("power_watts", profile.power_watts)
        tariff = _nonnegative("electricity_price_per_kwh", profile.electricity_price_per_kwh)
        fixed_rate = _nonnegative("annual_other_fixed_costs", profile.annual_other_fixed_costs)
        if years <= 0:
            raise ValueError("period_years must be greater than zero.")
        if resale > price:
            raise ValueError("resale_value_after_period cannot exceed purchase_price.")
        hours = annual_hours * years
        energy = hours * watts / 1000
        electricity = energy * tariff
        maintenance = maintenance_rate * years
        fixed = fixed_rate * years
        total = math.fsum((price, maintenance, electricity, fixed, -resale))
        if total < 0 or not all(math.isfinite(x) for x in (hours, energy, electricity, maintenance, fixed, total)):
            raise ValueError("printer ownership cost exceeds the finite numeric range or is negative.")
        per_hour = None if hours == 0 else total / hours
        if per_hour is not None and not math.isfinite(per_hour):
            raise ValueError("printer cost per hour exceeds the finite numeric range.")
        results.append(PrinterOwnershipResult(
            name, price, resale, maintenance, energy, electricity, fixed,
            total, hours, per_hour,
        ))
    results.sort(key=lambda item: (
        float("inf") if item.cost_per_print_hour is None else item.cost_per_print_hour,
        item.total_ownership_cost, item.name.casefold(),
    ))
    return PrinterOwnershipComparison(tuple(results), results[0].name, currency)
