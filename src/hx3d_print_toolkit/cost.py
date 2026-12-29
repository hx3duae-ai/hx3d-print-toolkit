"""Cost calculation utilities for 3D printing."""

from dataclasses import dataclass
import math

from .currencies import get_currency, normalize_language


@dataclass(frozen=True)
class CostBreakdown:
    material_cost: float
    electricity_cost: float
    labor_cost: float
    other_costs: float
    subtotal: float
    markup_amount: float
    total: float
    machine_cost: float = 0.0
    quantity: int = 1
    profit_margin_amount: float = 0.0
    filament_base_grams: float = 0.0
    filament_waste_grams: float = 0.0
    total_filament_grams: float = 0.0
    energy_kwh: float = 0.0
    tax_amount: float = 0.0
    additional_material_cost: float = 0.0
    currency_code: str | None = None
    language: str = "en"
    energy_source: str = "estimated"

    @property
    def total_material_cost(self) -> float:
        """Return the combined cost of direct and additional materials."""
        return _safe_sum(
            "total_material_cost", self.material_cost, self.additional_material_cost
        )

    @property
    def customer_total(self) -> float:
        """Return the selling price plus the calculated tax amount."""
        return _safe_sum("customer_total", self.total, self.tax_amount)

    def to_dict(self) -> dict[str, float | int | str | None]:
        """Return the cost report as a JSON-friendly dictionary."""
        return {
            "material_cost": self.material_cost,
            "additional_material_cost": self.additional_material_cost,
            "total_material_cost": self.total_material_cost,
            "electricity_cost": self.electricity_cost,
            "energy_kwh": self.energy_kwh,
            "energy_source": self.energy_source,
            "labor_cost": self.labor_cost,
            "machine_cost": self.machine_cost,
            "other_costs": self.other_costs,
            "subtotal": self.subtotal,
            "markup_amount": self.markup_amount,
            "profit_margin_amount": self.profit_margin_amount,
            "total": self.total,
            "tax_amount": self.tax_amount,
            "customer_total": self.customer_total,
            "quantity": self.quantity,
            "cost_per_item": self.cost_per_item,
            "filament_base_grams": self.filament_base_grams,
            "filament_waste_grams": self.filament_waste_grams,
            "total_filament_grams": self.total_filament_grams,
            "currency_code": self.currency_code,
            "language": self.language,
        }

    def __post_init__(self) -> None:
        _validate_quantity(self.quantity)
        if self.currency_code is not None:
            object.__setattr__(self, "currency_code", get_currency(self.currency_code).code)
        object.__setattr__(self, "language", normalize_language(self.language))
        if not isinstance(self.energy_source, str) or self.energy_source not in {"estimated", "measured"}:
            raise ValueError("energy_source must be estimated or measured.")
        numeric_fields = (
            "material_cost",
            "electricity_cost",
            "labor_cost",
            "other_costs",
            "subtotal",
            "markup_amount",
            "total",
            "machine_cost",
            "profit_margin_amount",
            "filament_base_grams",
            "filament_waste_grams",
            "total_filament_grams",
            "energy_kwh",
            "tax_amount",
            "additional_material_cost",
        )
        for field_name in numeric_fields:
            _validate_number(field_name, getattr(self, field_name))

    @property
    def cost_per_item(self) -> float:
        """Return the final cost allocated to each identical printed item."""
        return self.total / self.quantity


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


def _validate_quantity(value: int) -> int:
    """Return a finite, positive integer quantity or raise ValueError."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("quantity must be a positive integer.")

    try:
        finite_value = float(value)
    except OverflowError:
        raise ValueError("quantity is too large to calculate safely.") from None

    if not math.isfinite(finite_value):
        raise ValueError("quantity is too large to calculate safely.")

    return value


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


def calculate_machine_hourly_cost(
    *,
    printer_purchase_cost: float,
    expected_lifetime_hours: float,
    residual_value: float = 0,
    maintenance_cost_per_hour: float = 0,
) -> float:
    """Calculate machine depreciation and maintenance cost per print hour.

    All monetary inputs must use the same currency. Electricity is excluded
    because it is calculated separately by calculate_print_cost.
    """
    purchase = _validate_number("printer_purchase_cost", printer_purchase_cost)
    lifetime = _validate_number(
        "expected_lifetime_hours", expected_lifetime_hours
    )
    residual = _validate_number("residual_value", residual_value)
    maintenance = _validate_number(
        "maintenance_cost_per_hour", maintenance_cost_per_hour
    )

    if lifetime <= 0:
        raise ValueError("expected_lifetime_hours must be greater than zero.")
    if residual > purchase:
        raise ValueError("residual_value cannot exceed printer_purchase_cost.")

    depreciation = _checked_result(
        "depreciation_cost_per_hour", (purchase - residual) / lifetime
    )
    return _safe_sum("machine_cost_per_hour", depreciation, maintenance)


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
    machine_cost_per_hour: float = 0,
    quantity: int = 1,
    profit_margin_percent: float | None = None,
    filament_waste_percent: float = 0,
    tax_percent: float = 0,
    additional_material_cost: float = 0,
    currency_code: str | None = None,
    language: str = "en",
    measured_energy_kwh: float | None = None,
) -> CostBreakdown:
    """Calculate the cost and selling price of a 3D printing job.

    filament_grams is the slicer-reported baseline material estimate.
    filament_waste_percent adds an optional allowance on top of that
    estimate for material not already included (for example, failed prints
    or extra purge). Do not add supports or purge twice if the slicer grams
    already include them.

    All monetary inputs must use the same currency. The machine hourly rate
    covers user-estimated machine depreciation, maintenance, and wear; it
    must not include electricity already calculated separately. Quantity is
    the number of identical items produced by this print job.

    Use either markup_percent (a percentage added to cost) or
    profit_margin_percent (gross profit as a share of the final selling price),
    not both. additional_material_cost accepts a pre-calculated material
    total from the multi-material helper. tax_percent is supplied by the
    caller and is applied after the pre-tax selling price is calculated.
    If measured_energy_kwh is supplied, it replaces the watts-times-hours energy
    estimate for electricity costing. The print duration remains in use for
    machine and labor costing. Results are not rounded to currency minor units.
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
        "machine_cost_per_hour": machine_cost_per_hour,
        "filament_waste_percent": filament_waste_percent,
        "tax_percent": tax_percent,
        "additional_material_cost": additional_material_cost,
    }

    v = {
        name: _validate_number(name, value)
        for name, value in values.items()
    }
    validated_quantity = _validate_quantity(quantity)
    validated_currency = None if currency_code is None else get_currency(currency_code).code
    validated_language = normalize_language(language)
    validated_margin = (
        None
        if profit_margin_percent is None
        else _validate_number("profit_margin_percent", profit_margin_percent)
    )

    if validated_margin is not None and validated_margin >= 100:
        raise ValueError("profit_margin_percent must be less than 100.")
    if validated_margin is not None and v["markup_percent"] > 0:
        raise ValueError(
            "Choose either markup_percent or profit_margin_percent, not both."
        )

    waste_grams = _safe_multiply(
        "filament_waste_grams",
        v["filament_grams"],
        v["filament_waste_percent"] / 100,
    )
    total_filament_grams = _safe_sum(
        "total_filament_grams", v["filament_grams"], waste_grams
    )
    material = _safe_multiply(
        "material_cost",
        total_filament_grams / 1000,
        v["filament_price_per_kg"],
    )

    if measured_energy_kwh is None:
        energy_kwh = _safe_multiply(
            "energy_kwh",
            v["printer_power_watts"] / 1000,
            v["print_hours"],
        )
        energy_source = "estimated"
    else:
        energy_kwh = _validate_number("measured_energy_kwh", measured_energy_kwh)
        energy_source = "measured"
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
    machine = _safe_multiply(
        "machine_cost",
        v["print_hours"],
        v["machine_cost_per_hour"],
    )

    other = v["other_costs"]

    subtotal = _safe_sum(
        "subtotal",
        material,
        v["additional_material_cost"],
        electricity,
        labor,
        machine,
        other,
    )
    profit_margin_amount = 0.0
    if validated_margin is None:
        markup = _safe_multiply(
            "markup_amount", subtotal, v["markup_percent"] / 100
        )
        total = _safe_sum("total", subtotal, markup)
    else:
        markup = 0.0
        margin_fraction = validated_margin / 100
        total = _checked_result(
            "total", subtotal / (1 - margin_fraction)
        )
        profit_margin_amount = _safe_sum(
            "profit_margin_amount", total, -subtotal
        )

    tax_amount = _safe_multiply(
        "tax_amount", total, v["tax_percent"] / 100
    )
    _safe_sum("customer_total", total, tax_amount)

    return CostBreakdown(
        material_cost=material,
        electricity_cost=electricity,
        labor_cost=labor,
        other_costs=other,
        subtotal=subtotal,
        markup_amount=markup,
        total=total,
        machine_cost=machine,
        quantity=validated_quantity,
        profit_margin_amount=profit_margin_amount,
        filament_base_grams=v["filament_grams"],
        filament_waste_grams=waste_grams,
        total_filament_grams=total_filament_grams,
        energy_kwh=energy_kwh,
        tax_amount=tax_amount,
        additional_material_cost=v["additional_material_cost"],
        currency_code=validated_currency,
        language=validated_language,
        energy_source=energy_source,
    )
