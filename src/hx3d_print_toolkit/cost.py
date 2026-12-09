"""Cost calculation utilities for 3D printing."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class CostBreakdown:
    material_cost: float
    electricity_cost: float
    labor_cost: float
    other_costs: float
    subtotal: float
    markup_amount: float
    total: float


def _validate_number(name: str, value: float) -> float:
    """Return a finite, non-negative float or raise ValueError."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number.")

    try:
        number = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be a finite number.") from None

    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative.")

    return number


def _checked_result(name: str, value: float) -> float:
    """Reject arithmetic results that overflow to infinity or NaN."""
    if not math.isfinite(value):
        raise ValueError(f"{name} is too large to calculate safely.")
    return value


def _safe_multiply(name: str, left: float, right: float) -> float:
    return _checked_result(name, left * right)


def _safe_sum(name: str, *values: float) -> float:
    try:
        result = math.fsum(values)
    except OverflowError:
        raise ValueError(f"{name} is too large to calculate safely.") from None
    return _checked_result(name, result)


def calculate_print_cost(
    *,
    filament_grams: float,
    filament_price_per_kg: float,
    print_hours: float,
    printer_power_watts: float,
    electricity_price_per_kwh: float,
    labor_minutes: float = 0,
    labor_rate_per_hour: float = 0,
    other_costs: float = 0,
    markup_percent: float = 0,
) -> CostBreakdown:
    """Calculate the cost of a 3D printing job.

    All monetary inputs must use the same currency. The markup percentage is
    added to the subtotal (cost-plus markup); it is not a profit-margin rate.
    Results use Python floating-point arithmetic and are not currency-rounded.
    """
    values = {
        "filament_grams": filament_grams,
        "filament_price_per_kg": filament_price_per_kg,
        "print_hours": print_hours,
        "printer_power_watts": printer_power_watts,
        "electricity_price_per_kwh": electricity_price_per_kwh,
        "labor_minutes": labor_minutes,
        "labor_rate_per_hour": labor_rate_per_hour,
        "other_costs": other_costs,
        "markup_percent": markup_percent,
    }

    v = {
        name: _validate_number(name, value)
        for name, value in values.items()
    }

    material = _safe_multiply(
        "material_cost",
        v["filament_grams"] / 1000,
        v["filament_price_per_kg"],
    )

    energy_kwh = _safe_multiply(
        "energy_kwh",
        v["printer_power_watts"] / 1000,
        v["print_hours"],
    )
    electricity = _safe_multiply(
        "electricity_cost",
        energy_kwh,
        v["electricity_price_per_kwh"],
    )

    labor = _safe_multiply(
        "labor_cost",
        v["labor_minutes"] / 60,
        v["labor_rate_per_hour"],
    )

    other = v["other_costs"]

    subtotal = _safe_sum(
        "subtotal", material, electricity, labor, other
    )
    markup = _safe_multiply(
        "markup_amount", subtotal, v["markup_percent"] / 100
    )
    total = _safe_sum("total", subtotal, markup)

    return CostBreakdown(
        material_cost=material,
        electricity_cost=electricity,
        labor_cost=labor,
        other_costs=other,
        subtotal=subtotal,
        markup_amount=markup,
        total=total,
    )
