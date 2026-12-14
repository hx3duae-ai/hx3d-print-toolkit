# Twenty additional commercial and production workflows

This expansion adds 20 standalone APIs. All values are explicitly supplied by the calling application. These calculators do not connect to a live printer, supplier, carrier, inventory ledger, accounting package, or warranty system. Monetary inputs in one calculation must use one currency.

## Returns, warranty, product profitability

### 1. Returns and disposition impact

```python
from hx3d_print_toolkit import ReturnDisposition, calculate_return_impact

returns = calculate_return_impact(ReturnDisposition(
    returned_units=10, refunded_units=8, restockable_units=4,
    rework_units=3, scrapped_units=3, refund_per_unit=20,
    return_shipping_cost=5, inspection_cost_per_unit=1,
    restock_cost_per_unit=2, rework_cost_per_unit=4,
    salvage_value_per_scrapped_unit=1,
))
```

Every returned unit must be classified exactly once as restockable, rework, or scrap. Refund counts may be lower than returns (for example, exchanges). Salvage value is a credit against return impact.

### 2. Warranty reserve

```python
from hx3d_print_toolkit import calculate_warranty_reserve

reserve = calculate_warranty_reserve(
    units_covered=500, claim_rate_percent=4,
    parts_cost_per_claim=12, labor_hours_per_claim=.4,
    labor_rate_per_hour=35, shipping_per_claim=8,
    contingency_percent=15,
)
```

Expected claims are mathematical estimates and can be fractional. Claim rate and contingency are assumptions supplied by the caller; this is not an actuarial guarantee or accounting policy decision.

### 3. Product profitability portfolio

```python
from hx3d_print_toolkit import ProductPerformanceInput, analyze_product_profitability

portfolio = analyze_product_profitability([
    ProductPerformanceInput("Desk stand", 40, 800, 300, 120),
    ProductPerformanceInput("Cable clip", 150, 450, 140, 80),
])
```

Products are ranked by operating profit, with contribution-margin leader reported separately. Fixed costs must be allocated consistently and the reporting period/currency must match for every product.

## Forecasting and stock control

### 4. Weighted demand forecast

```python
from hx3d_print_toolkit import forecast_demand

forecast = forecast_demand(
    [12, 18, 20, 24, 30, 33],
    periods_ahead=3,
    trend_factor=.25,
)
```

Later periods receive larger default weights. The optional trend factor scales the simple first-to-last linear trend. This is an explainable baseline forecast, not a seasonal or machine-learning model. Supply data at equal period lengths.

### 5. Lead-time reorder policy

```python
from hx3d_print_toolkit import calculate_reorder_policy

policy = calculate_reorder_policy(
    average_daily_usage_grams=85,
    supplier_lead_time_days=9,
    on_hand_grams=1100,
    reserved_grams=150,
    safety_stock_grams=300,
    spool_weight_grams=1000,
    minimum_order_spools=2,
)
```

The reorder point is lead-time demand plus safety stock. Reserved stock is excluded from available grams. Suggested purchase quantity is rounded to whole spools and respects the minimum order quantity.

### 6. Inventory valuation

```python
from hx3d_print_toolkit import InventoryLot, value_material_inventory

valuation = value_material_inventory([
    InventoryLot("PLA-BLK-01", 1200, 78),
    InventoryLot("PLA-BLK-02", 800, 84),
], issue_quantity_grams=500)
```

The report calculates stock value and weighted-average price, then estimates an issue using FIFO in the supplied lot order. It does not mutate stock or determine tax/accounting treatment.

### 7. Planned-versus-actual material consumption

```python
from hx3d_print_toolkit import MaterialConsumptionInput, compare_material_consumption

variance = compare_material_consumption([
    MaterialConsumptionInput("PLA Black", 100, 114, 82),
    MaterialConsumptionInput("PETG White", 40, 38, 95),
])
```

Positive cost variance means material spend exceeded plan; negative variance means underspend. Quantities are compared within each named material and rates are caller-supplied.

### 8. Waste source Pareto

```python
from hx3d_print_toolkit import WasteObservation, analyze_material_waste

waste = analyze_material_waste([
    WasteObservation("Supports", 80, 80),
    WasteObservation("Purge tower", 35, 95),
    WasteObservation("Failed prints", 50, 80),
])
```

Sources are grouped case-insensitively and ranked by estimated material cost. Enter each observation's material cost per kg; different material rates can be included for the same source.

## Production processes and machine reliability

### 9. Auxiliary process energy

```python
from hx3d_print_toolkit import EnergyProcessStep, calculate_process_energy

energy = calculate_process_energy([
    EnergyProcessStep("Filament dryer", 300, 4),
    EnergyProcessStep("UV curing", 60, 1.5, cycles=2),
], electricity_price_per_kwh=.30)
```

Use for dryers, curing equipment, compressors, and other auxiliary stages. Power is a caller-entered rated/estimated input, not a smart-meter reading.

### 10. Printer reliability

```python
from hx3d_print_toolkit import analyze_printer_reliability

reliability = analyze_printer_reliability(
    operating_hours=1200, failure_count=4,
    downtime_hours=18, repair_cost_total=260,
)
```

Reports MTBF, MTTR, time availability, repair cost per operating hour, and failures per 1,000 operating hours. Use consistent recorded operating and downtime periods.

### 11. Multi-printer dispatch heuristic

```python
from hx3d_print_toolkit import FleetPrinter, FleetJob, schedule_fleet_jobs

schedule = schedule_fleet_jobs(
    printers=[
        FleetPrinter("Printer A", ("PLA",)),
        FleetPrinter("Printer B", ("PLA", "PETG")),
    ],
    jobs=[
        FleetJob("ORDER-1", {"Printer A": 5, "Printer B": 4},
                 required_capabilities=("PETG",), priority=5, due_hour=12),
        FleetJob("ORDER-2", {"Printer A": 2}, priority=3),
    ],
)
```

Jobs are considered by priority, due time, and release time, then assigned to the eligible printer with earliest finish. Compatibility is only as good as the capability tags and duration estimates supplied. This greedy heuristic is not a globally optimal schedule and does not model queue changeovers, operator shifts, or live printer status.

### 12. Material changeover costing

```python
from hx3d_print_toolkit import MaterialChangeoverRule, analyze_material_changeovers

changeovers = analyze_material_changeovers(
    ["PLA Black", "PLA White", "PETG"],
    [
        MaterialChangeoverRule("PLA Black", "PLA White", 8, 3, 80, 30),
        MaterialChangeoverRule("PLA White", "PETG", 12, 6, 100, 30),
    ],
)
```

Every adjacent material transition needs an explicit rule. The calculator includes purge filament and operator time, but does not generate purge quantities from slicer settings automatically.

## Fulfilment and delivery

### 13. End-to-end production lead time

```python
from hx3d_print_toolkit import LeadTimeStage, estimate_production_lead_time

lead_time = estimate_production_lead_time(
    [
        LeadTimeStage("Printing", 7),
        LeadTimeStage("Finishing", 2),
        LeadTimeStage("Quality check", .5),
        LeadTimeStage("Packing", .5),
    ],
    queue_wait_hours=4, non_working_hours=12, working_hours_per_day=8,
)
```

Stages are sequential in the order supplied. Add queue and non-working delays explicitly; this does not derive a date from a calendar or promise carrier delivery.

### 14. Dimensional/billable weight

```python
from hx3d_print_toolkit import calculate_dimensional_weight

weight = calculate_dimensional_weight(
    length_cm=40, width_cm=30, height_cm=20,
    actual_weight_kg=3.8, divisor_cm3_per_kg=5000,
    rounding_increment_kg=.5,
)
```

Carrier dimensional divisor and rounding increment must be entered from the actual service terms. The result is not a shipping price.

### 15. Shipping quote comparison

```python
from hx3d_print_toolkit import ShippingServiceOffer, compare_shipping_offers

quotes = compare_shipping_offers([
    ShippingServiceOffer("Service A", 22, fuel_surcharge=2, delivery_days=1, tracking_included=True),
    ShippingServiceOffer("Service B", 17, fuel_surcharge=1, delivery_days=3, tracking_included=True),
])
```

Compares caller-provided quote totals and delivery-day estimates; lowest cost and fastest provider may differ. No carrier rates or coverage data are looked up.

## Pricing, overhead, and business reporting

### 16. Activity-based overhead allocation

```python
from hx3d_print_toolkit import OverheadDriver, allocate_overhead

allocation = allocate_overhead(
    total_overhead=900,
    drivers=[
        OverheadDriver("Desk stand", 60),
        OverheadDriver("Cable clip", 30),
    ],
)
```

Choose a consistent driver such as machine hours, labor hours, or units. The allocation is proportional and does not choose the accounting basis for you.

### 17. Payment and marketplace fee stack

```python
from hx3d_print_toolkit import FeeLayer, calculate_fee_stack

fees = calculate_fee_stack(
    transaction_amount=500,
    transaction_count=2,
    layers=[
        FeeLayer("Payment gateway", percent=2.9, fixed_per_transaction=1),
        FeeLayer("Marketplace", percent=5),
    ],
)
```

Each percentage applies to the same supplied transaction amount; each fixed fee applies per transaction count. This avoids silently compounding percentage fees on one another.

### 18. Minimum selling price after fees

```python
from hx3d_print_toolkit import calculate_price_floor

floor = calculate_price_floor(
    direct_cost=35, allocated_overhead=6, fixed_fees_per_unit=1,
    payment_fee_percent=2.9, marketplace_fee_percent=0,
    target_margin_percent=30, tax_percent=5,
)
```

Solves for pre-tax price that preserves the requested gross margin after percentage fees and per-unit costs. Tax is added for checkout presentation and is not counted as profit.

### 19. Sales trend summary

```python
from hx3d_print_toolkit import SalesPeriod, analyze_sales_trends

trends = analyze_sales_trends([
    SalesPeriod("2026-Q1", 12000, 7500, 210),
    SalesPeriod("2026-Q2", 14500, 8900, 245),
    SalesPeriod("2026-Q3", 15800, 9600, 270),
])
```

Reports total revenue/cost/profit, overall margin, first-to-last growth, and best/worst revenue period. Period labels must be supplied in chronological order and each must cover the same duration.

### 20. Quality inspection sampling plan

```python
from hx3d_print_toolkit import plan_quality_inspection

inspection = plan_quality_inspection(
    lot_quantity=250,
    sample_percent=10,
    inspection_minutes_per_unit=2.5,
    labor_rate_per_hour=35,
    assumed_defect_prevalence_percent=3,
)
```

Calculates sample size, estimated inspection hours/cost, and the probability of detecting at least one defect under an independent random-sample assumption. This is an illustrative planning model, not a statistically approved acceptance-sampling standard.

## General limitations

All tools are deterministic calculation APIs. No live sales, inventory, production, supplier, shipping, or accounting records are fetched or changed. They do not provide legal, tax, accounting, quality-certification, or statistical acceptance guidance. Validate assumptions against actual business records and applicable service/quality requirements.
