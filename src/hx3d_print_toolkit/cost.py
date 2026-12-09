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
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number.")

    try:
        number = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be a finite number.") from None

    if not math.isfinite(number) or number < 0:
        raise ValueError(
            f"{name} must be finite and non-negative."
        )

    return number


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

    All monetary inputs must use the same currency.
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

    material = (
        v["filament_grams"] / 1000
        * v["filament_price_per_kg"]
    )

    energy_kwh = (
        v["printer_power_watts"] / 1000
        * v["print_hours"]
    )

    electricity = (
        energy_kwh * v["electricity_price_per_kwh"]
    )

    labor = (
        v["labor_minutes"] / 60
        * v["labor_rate_per_hour"]
    )

    other = v["other_costs"]

    subtotal = material + electricity + labor + other

    markup = subtotal * v["markup_percent"] / 100

    return CostBreakdown(
        material_cost=material,
        electricity_cost=electricity,
        labor_cost=labor,
        other_costs=other,
        subtotal=subtotal,
        markup_amount=markup,
        total=subtotal + markup,
    )
