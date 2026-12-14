# Advanced calculator workflows

## Multi-product order costing

Use `PrintOrderItem` for each distinct product in a customer order. Monetary values for all lines and order-level costs must share the same currency.

```python
from hx3d_print_toolkit import PrintOrderItem, calculate_print_order

order = calculate_print_order(
    [
        PrintOrderItem(
            name="Desk stand",
            quantity=10,
            unit_production_cost=5.50,
            unit_selling_price=18,
            failure_rate_percent=8,
            sample_cost=25,
        ),
        PrintOrderItem(
            name="Cable clip set",
            quantity=4,
            unit_production_cost=3,
            unit_selling_price=9,
        ),
    ],
    packaging_cost=12,
    shipping_cost=18,
    labor_overhead=10,
    discount_percent=5,
    payment_fee_percent=2.5,
    tax_percent=5,
    currency_code="AED",
    language="ar",
)
print(order.to_dict())
```

The order report separates gross merchandise revenue, discounts, net revenue, base production cost, expected failed-attempt reserve, sample cost, packaging, shipping, labor overhead, other costs, payment fees, tax, customer total, and estimated profit. Tax is shown on the customer total but excluded from business revenue and profit. Payment fees are estimated on discounted merchandise revenue.

### Failure and reprint reserve

`failure_rate_percent` is interpreted as the probability that one production attempt fails. For a target of saleable units, expected failed attempts are estimated as:

`quantity × failure_rate / (100 − failure_rate)`

This is an expected-value allowance and may be fractional; it is not a physical print count or a guaranteed failure prediction. Set the rate using the shop's own historical data. A 100% failure rate is rejected because no finite expected attempt count exists.

### Prototype and sample cost

```python
from hx3d_print_toolkit import amortize_sample_cost

sample = amortize_sample_cost(
    sample_cost=120,
    expected_sales_units=40,
    allocated_sales_units=10,
)
print(sample.to_dict())
```

This reports the sample cost per expected sale, the amount allocated to the specified sales quantity, and the remaining unallocated sample cost. In order costing, `sample_cost` is a one-off amount for that product line and is not multiplied by order quantity.

## Pricing and quantity scenarios

```python
from hx3d_print_toolkit import compare_pricing_scenarios

comparison = compare_pricing_scenarios(
    unit_variable_cost=8.5,
    quantities=[10, 25, 50, 100],
    selling_prices=[15, 18, 22],
    fixed_costs=75,
    payment_fee_percent=2.5,
    tax_percent=5,
)
print(comparison.to_dict())
```

The calculator evaluates each quantity/price pair and reports revenue, variable and fixed costs, payment fees, tax, profit, margin, and break-even quantity. The grid is limited to 500 combinations. Tax is a checkout estimate and does not increase business profit. The best-profit and best-margin indices refer to the order of the returned scenarios.

## Printer-farm operating cost allocation

```python
from hx3d_print_toolkit import PrinterFarmProfile, allocate_print_hours

plan = allocate_print_hours(
    required_hours=24,
    printers=[
        PrinterFarmProfile(
            name="Printer A",
            available_hours=10,
            machine_cost_per_hour=0.75,
            power_watts=120,
            electricity_price_per_kwh=0.30,
        ),
        PrinterFarmProfile(
            name="Printer B",
            available_hours=20,
            machine_cost_per_hour=0.45,
            power_watts=180,
            electricity_price_per_kwh=0.30,
        ),
    ],
)
print(plan.to_dict())
```

The allocator uses the lowest estimated combined machine and electricity cost per hour first, subject to each printer's supplied available hours. It reports assignments and any hours that could not be allocated. Machine cost per hour must exclude electricity because electricity is calculated separately.

This is a cost-first estimate only. It does not know printer compatibility, job splitting restrictions, maintenance windows, staffing, queues, or printer-specific print speeds. Confirm that each selected printer can physically and technically run the job before using the allocation.

## Assumptions and limits

- No exchange rate is fetched or inferred. All amounts in one order/scenario must already use the same currency.
- Currency formatting remains a presentation concern; calculations do not round intermediate values to currency minor units.
- Payment fee and tax percentages are caller-supplied assumptions, not gateway or tax advice.
- Reprint reserve is an expected-value model based on a user-supplied failure rate, not a failure prediction.
- Sample cost can be amortized across expected sales or included as a one-off product-line cost; do not count it in both places.
- Printer-farm allocation is not a scheduling or compatibility engine.

## Arabic and English order reports

`format_print_order_report` formats an existing order result without changing any calculation:

```python
from hx3d_print_toolkit import format_print_order_report

arabic_report = format_print_order_report(order, language="ar")
english_report = format_print_order_report(order, language="en")
print(arabic_report)
```

A currency code must be present on the report or supplied to the formatter. The output uses the ISO currency code to avoid ambiguous currency symbols, and Arabic formatting uses right-to-left-friendly Arabic digits and separators.
