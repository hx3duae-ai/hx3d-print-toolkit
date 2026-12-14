"""Order-level costing for multi-product 3D printing jobs."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .currencies import get_currency, normalize_language


def _amount(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be finite and non-negative.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return result


def _quantity(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    try:
        if not math.isfinite(float(value)):
            raise ValueError
    except OverflowError:
        raise ValueError(f"{name} is too large to calculate safely.") from None
    return value


def _sum(name: str, *values: float) -> float:
    try:
        result = math.fsum(values)
    except OverflowError:
        raise ValueError(f"{name} is too large to calculate safely.") from None
    if not math.isfinite(result):
        raise ValueError(f"{name} is too large to calculate safely.")
    return result


def _multiply(name: str, left: float, right: float) -> float:
    result = left * right
    if not math.isfinite(result):
        raise ValueError(f"{name} is too large to calculate safely.")
    return result


@dataclass(frozen=True)
class PrintOrderItem:
    """One product line; monetary values share the order currency.

    unit_production_cost is the full cost to produce one saleable unit before
    the expected failed-attempt allowance. sample_cost is the total one-off
    prototype/sample cost for this product line.
    """

    name: str
    quantity: int
    unit_production_cost: float
    unit_selling_price: float
    failure_rate_percent: float = 0.0
    sample_cost: float = 0.0


@dataclass(frozen=True)
class PrintOrderLineResult:
    name: str
    quantity: int
    unit_production_cost: float
    unit_selling_price: float
    base_production_cost: float
    expected_failed_attempts: float
    reprint_reserve_cost: float
    sample_cost: float
    total_line_cost: float
    gross_revenue: float
    allocated_discount: float
    net_revenue: float
    gross_profit_before_order_fees: float

    def to_dict(self) -> dict[str, str | int | float]:
        return {
            "name": self.name,
            "quantity": self.quantity,
            "unit_production_cost": self.unit_production_cost,
            "unit_selling_price": self.unit_selling_price,
            "base_production_cost": self.base_production_cost,
            "expected_failed_attempts": self.expected_failed_attempts,
            "reprint_reserve_cost": self.reprint_reserve_cost,
            "sample_cost": self.sample_cost,
            "total_line_cost": self.total_line_cost,
            "gross_revenue": self.gross_revenue,
            "allocated_discount": self.allocated_discount,
            "net_revenue": self.net_revenue,
            "gross_profit_before_order_fees": self.gross_profit_before_order_fees,
        }


@dataclass(frozen=True)
class PrintOrderReport:
    items: tuple[PrintOrderLineResult, ...]
    currency_code: str | None
    language: str
    quantity: int
    gross_revenue: float
    discount_amount: float
    net_revenue: float
    production_cost: float
    reprint_reserve_cost: float
    sample_cost: float
    packaging_cost: float
    shipping_cost: float
    labor_overhead: float
    other_costs: float
    payment_fee: float
    total_cost: float
    profit: float
    profit_margin_percent: float
    tax_amount: float
    customer_total: float

    def to_dict(self) -> dict[str, object]:
        return {
            "currency_code": self.currency_code,
            "language": self.language,
            "quantity": self.quantity,
            "gross_revenue": self.gross_revenue,
            "discount_amount": self.discount_amount,
            "net_revenue": self.net_revenue,
            "production_cost": self.production_cost,
            "reprint_reserve_cost": self.reprint_reserve_cost,
            "sample_cost": self.sample_cost,
            "packaging_cost": self.packaging_cost,
            "shipping_cost": self.shipping_cost,
            "labor_overhead": self.labor_overhead,
            "other_costs": self.other_costs,
            "payment_fee": self.payment_fee,
            "total_cost": self.total_cost,
            "profit": self.profit,
            "profit_margin_percent": self.profit_margin_percent,
            "tax_amount": self.tax_amount,
            "customer_total": self.customer_total,
            "items": [item.to_dict() for item in self.items],
        }


def calculate_print_order(
    items: tuple[PrintOrderItem, ...] | list[PrintOrderItem],
    *,
    packaging_cost: float = 0,
    shipping_cost: float = 0,
    labor_overhead: float = 0,
    other_costs: float = 0,
    discount_percent: float = 0,
    fixed_discount: float = 0,
    payment_fee_percent: float = 0,
    tax_percent: float = 0,
    currency_code: str | None = None,
    language: str = "en",
) -> PrintOrderReport:
    """Calculate a multi-product order, expected reprints, samples, and fees.

    failure_rate_percent is the probability that one production attempt fails.
    Expected extra attempts for the requested saleable quantity are
    quantity * p / (1-p), so the estimate can be fractional. It is a planning
    expectation, not a promise that a fractional physical print is produced.
    Sample cost is a one-off cost for the line and is not multiplied by sales
    quantity. Discounts are applied proportionally across item revenue.
    Payment fees are estimated on discounted merchandise revenue. Tax is
    shown separately and is not counted as business revenue or profit.
    """
    if isinstance(items, (str, bytes)):
        raise ValueError("items must be a non-empty iterable of PrintOrderItem.")
    try:
        lines = tuple(items)
    except TypeError:
        raise ValueError("items must be a non-empty iterable of PrintOrderItem.") from None
    if not lines:
        raise ValueError("at least one order item is required.")
    if len(lines) > 500:
        raise ValueError("an order cannot contain more than 500 item lines.")

    currency = None if currency_code is None else get_currency(currency_code).code
    lang = normalize_language(language)
    discount_pct = _amount("discount_percent", discount_percent)
    fixed_discount_value = _amount("fixed_discount", fixed_discount)
    fee_pct = _amount("payment_fee_percent", payment_fee_percent)
    tax_pct = _amount("tax_percent", tax_percent)
    if discount_pct > 100:
        raise ValueError("discount_percent must not exceed 100.")
    if fee_pct > 1000 or tax_pct > 1000:
        raise ValueError("fee and tax percentages must not exceed 1000.")

    gross = 0.0
    prepared: list[tuple[PrintOrderItem, int, float, float, float, float, float]] = []
    total_quantity = 0
    for index, item in enumerate(lines):
        if not isinstance(item, PrintOrderItem):
            raise ValueError(f"items[{index}] must be a PrintOrderItem.")
        if not isinstance(item.name, str) or not item.name.strip():
            raise ValueError(f"items[{index}].name must not be empty.")
        qty = _quantity(f"items[{index}].quantity", item.quantity)
        unit_cost = _amount(f"items[{index}].unit_production_cost", item.unit_production_cost)
        unit_price = _amount(f"items[{index}].unit_selling_price", item.unit_selling_price)
        failure = _amount(f"items[{index}].failure_rate_percent", item.failure_rate_percent)
        sample = _amount(f"items[{index}].sample_cost", item.sample_cost)
        if failure >= 100:
            raise ValueError(f"items[{index}].failure_rate_percent must be less than 100.")
        base = _multiply(f"items[{index}].base_production_cost", qty, unit_cost)
        attempts = _multiply(f"items[{index}].expected_failed_attempts", qty, failure / (100 - failure))
        reprints = _multiply(f"items[{index}].reprint_reserve_cost", attempts, unit_cost)
        line_gross = _multiply(f"items[{index}].gross_revenue", qty, unit_price)
        gross = _sum("gross_revenue", gross, line_gross)
        total_quantity += qty
        if total_quantity > 10**12:
            raise ValueError("order quantity is too large to calculate safely.")
        prepared.append((item, qty, base, attempts, reprints, sample, line_gross))

    pct_discount = _multiply("percentage_discount", gross, discount_pct / 100)
    discount = _sum("discount_amount", pct_discount, fixed_discount_value)
    if discount > gross:
        raise ValueError("discount cannot exceed gross merchandise revenue.")

    packaging = _amount("packaging_cost", packaging_cost)
    shipping = _amount("shipping_cost", shipping_cost)
    labor = _amount("labor_overhead", labor_overhead)
    other = _amount("other_costs", other_costs)
    net_revenue = gross - discount
    payment_fee = _multiply("payment_fee", net_revenue, fee_pct / 100)
    tax = _multiply("tax_amount", net_revenue, tax_pct / 100)

    results: list[PrintOrderLineResult] = []
    total_production = 0.0
    total_reprints = 0.0
    total_samples = 0.0
    for item, qty, base, attempts, reprints, sample, line_gross in prepared:
        share = 0.0 if gross == 0 else line_gross / gross
        line_discount = _multiply("allocated_discount", discount, share)
        line_net = line_gross - line_discount
        line_cost = _sum("line_cost", base, reprints, sample)
        total_production = _sum("production_cost", total_production, base)
        total_reprints = _sum("reprint_reserve_cost", total_reprints, reprints)
        total_samples = _sum("sample_cost", total_samples, sample)
        results.append(PrintOrderLineResult(
            name=item.name.strip(), quantity=qty,
            unit_production_cost=_amount("unit_production_cost", item.unit_production_cost),
            unit_selling_price=_amount("unit_selling_price", item.unit_selling_price),
            base_production_cost=base, expected_failed_attempts=attempts,
            reprint_reserve_cost=reprints, sample_cost=sample,
            total_line_cost=line_cost, gross_revenue=line_gross,
            allocated_discount=line_discount, net_revenue=line_net,
            gross_profit_before_order_fees=line_net - line_cost,
        ))

    total_cost = _sum(
        "total_cost", total_production, total_reprints, total_samples,
        packaging, shipping, labor, other, payment_fee,
    )
    profit = net_revenue - total_cost
    if not math.isfinite(profit):
        raise ValueError("profit is too large to calculate safely.")
    margin = 0.0 if net_revenue == 0 else profit / net_revenue * 100
    if not math.isfinite(margin):
        raise ValueError("profit margin is too large to calculate safely.")
    customer_total = _sum("customer_total", net_revenue, tax)
    return PrintOrderReport(
        items=tuple(results), currency_code=currency, language=lang,
        quantity=total_quantity, gross_revenue=gross, discount_amount=discount,
        net_revenue=net_revenue, production_cost=total_production,
        reprint_reserve_cost=total_reprints, sample_cost=total_samples,
        packaging_cost=packaging, shipping_cost=shipping, labor_overhead=labor,
        other_costs=other, payment_fee=payment_fee, total_cost=total_cost,
        profit=profit, profit_margin_percent=margin, tax_amount=tax,
        customer_total=customer_total,
    )


@dataclass(frozen=True)
class SampleAmortization:
    sample_cost: float
    expected_sales_units: int
    sample_cost_per_unit: float
    allocated_sample_cost: float
    unallocated_sample_cost: float

    def to_dict(self) -> dict[str, float | int]:
        return {
            "sample_cost": self.sample_cost,
            "expected_sales_units": self.expected_sales_units,
            "sample_cost_per_unit": self.sample_cost_per_unit,
            "allocated_sample_cost": self.allocated_sample_cost,
            "unallocated_sample_cost": self.unallocated_sample_cost,
        }


def amortize_sample_cost(
    *, sample_cost: float, expected_sales_units: int, allocated_sales_units: int | None = None
) -> SampleAmortization:
    """Spread a one-off prototype cost over an expected sales quantity."""
    cost = _amount("sample_cost", sample_cost)
    expected = _quantity("expected_sales_units", expected_sales_units)
    allocated = expected if allocated_sales_units is None else _quantity(
        "allocated_sales_units", allocated_sales_units
    )
    if allocated > expected:
        raise ValueError("allocated_sales_units cannot exceed expected_sales_units.")
    per_unit = cost / expected
    allocated_cost = _multiply("allocated_sample_cost", per_unit, allocated)
    return SampleAmortization(
        sample_cost=cost, expected_sales_units=expected,
        sample_cost_per_unit=per_unit, allocated_sample_cost=allocated_cost,
        unallocated_sample_cost=cost - allocated_cost,
    )


def format_print_order_report(
    report: PrintOrderReport,
    currency_code: str | None = None,
    *,
    language: str | None = None,
    native_digits: bool | None = None,
) -> dict[str, object]:
    """Format an order report with Arabic or English labels and currency values.

    Formatting is presentation-only. It does not change calculated values.
    A currency code is required either on the report or as an explicit argument.
    """
    from .currencies import format_currency_amount

    if not isinstance(report, PrintOrderReport):
        raise ValueError("report must be a PrintOrderReport.")
    selected_currency = currency_code or report.currency_code
    if selected_currency is None:
        raise ValueError("currency_code is required to format an order report.")
    lang = normalize_language(language or report.language)
    labels = {
        "en": {
            "title": "3D Printing Order Summary", "quantity": "Items",
            "gross_revenue": "Gross revenue", "discount_amount": "Discount",
            "net_revenue": "Net revenue", "production_cost": "Production cost",
            "reprint_reserve_cost": "Expected reprint reserve", "sample_cost": "Prototype/sample cost",
            "packaging_cost": "Packaging", "shipping_cost": "Shipping",
            "labor_overhead": "Labor overhead", "other_costs": "Other costs",
            "payment_fee": "Payment fee", "total_cost": "Total business cost",
            "profit": "Estimated profit", "profit_margin_percent": "Profit margin",
            "tax_amount": "Tax", "customer_total": "Customer total",
            "product": "Product", "unit_count": "Quantity", "line_cost": "Line cost",
            "line_revenue": "Net line revenue", "failure_reserve": "Reprint reserve",
            "samples": "Sample cost", "line_profit": "Line profit before order fees",
        },
        "ar": {
            "title": "ملخص طلب الطباعة ثلاثية الأبعاد", "quantity": "عدد القطع",
            "gross_revenue": "إجمالي المبيعات قبل الخصم", "discount_amount": "الخصم",
            "net_revenue": "صافي المبيعات", "production_cost": "تكلفة الإنتاج",
            "reprint_reserve_cost": "مخصص إعادة الطباعة المتوقع", "sample_cost": "تكلفة النموذج والعينة",
            "packaging_cost": "التغليف", "shipping_cost": "الشحن",
            "labor_overhead": "تكلفة العمل الإضافية", "other_costs": "تكاليف أخرى",
            "payment_fee": "رسوم الدفع", "total_cost": "إجمالي تكلفة النشاط",
            "profit": "الربح التقديري", "profit_margin_percent": "هامش الربح",
            "tax_amount": "الضريبة", "customer_total": "الإجمالي على العميل",
            "product": "المنتج", "unit_count": "الكمية", "line_cost": "تكلفة السطر",
            "line_revenue": "صافي إيراد المنتج", "failure_reserve": "مخصص إعادة الطباعة",
            "samples": "تكلفة العينة", "line_profit": "ربح المنتج قبل رسوم الطلب",
        },
    }[lang]
    money_fields = (
        "gross_revenue", "discount_amount", "net_revenue", "production_cost",
        "reprint_reserve_cost", "sample_cost", "packaging_cost", "shipping_cost",
        "labor_overhead", "other_costs", "payment_fee", "total_cost", "profit",
        "tax_amount", "customer_total",
    )
    summary: dict[str, object] = {
        "title": labels["title"],
        "currency_code": selected_currency,
        "language": lang,
        labels["quantity"]: report.quantity,
    }
    for field in money_fields:
        summary[labels[field]] = format_currency_amount(
            getattr(report, field), selected_currency,
            language=lang, native_digits=native_digits,
        )
    summary[labels["profit_margin_percent"]] = (
        f"{report.profit_margin_percent:.2f}%"
        if lang == "en" else
        f"{report.profit_margin_percent:.2f}%".translate(
            str.maketrans("0123456789.-", "٠١٢٣٤٥٦٧٨٩٫−")
        )
    )
    summary["items"] = [
        {
            labels["product"]: item.name,
            labels["unit_count"]: item.quantity,
            labels["line_cost"]: format_currency_amount(
                item.total_line_cost, selected_currency,
                language=lang, native_digits=native_digits,
            ),
            labels["line_revenue"]: format_currency_amount(
                item.net_revenue, selected_currency,
                language=lang, native_digits=native_digits,
            ),
            labels["failure_reserve"]: format_currency_amount(
                item.reprint_reserve_cost, selected_currency,
                language=lang, native_digits=native_digits,
            ),
            labels["samples"]: format_currency_amount(
                item.sample_cost, selected_currency,
                language=lang, native_digits=native_digits,
            ),
            labels["line_profit"]: format_currency_amount(
                item.gross_profit_before_order_fees, selected_currency,
                language=lang, native_digits=native_digits,
            ),
        }
        for item in report.items
    ]
    return summary
