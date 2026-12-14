# Ten production operations workflows

This release adds ten independent calculator workflows. Each uses explicit inputs supplied by the calling application; none reads printer telemetry, changes inventory, creates purchase orders, or updates an accounting system.

## 1. Preventive maintenance plan

```python
from hx3d_print_toolkit import MaintenanceInterval, plan_preventive_maintenance

plan = plan_preventive_maintenance(
    printer_name="P2S",
    current_print_hours=1050,
    intervals=[
        MaintenanceInterval("Clean rails", 100, 1000, estimated_cost=10, downtime_hours=.25),
        MaintenanceInterval("Inspect belt", 500, 500, estimated_cost=5, downtime_hours=.5),
        MaintenanceInterval("Replace nozzle", 300, 400, estimated_cost=35, downtime_hours=1),
    ],
)
```

Service due dates are based on cumulative print-hour meter readings. Only due-now and overdue tasks are included in immediate estimated maintenance cost and downtime.

## 2. Downtime impact

```python
from hx3d_print_toolkit import calculate_downtime_impact

impact = calculate_downtime_impact(
    planned_available_hours=160,
    actual_downtime_hours=8,
    units_per_print_hour=1.5,
    contribution_per_unit=18,
    overtime_recovery_hours=2,
)
```

Contribution per unit means selling revenue minus variable costs. Output represents delayed or at-risk production, not guaranteed lost sales. Overtime recovery is capped at the downtime hours.

## 3. Production yield and quality loss

```python
from hx3d_print_toolkit import analyze_production_yield

yield_report = analyze_production_yield(
    units_started=200,
    first_pass_good_units=178,
    reworked_good_units=12,
    scrapped_units=7,
    rework_cost_per_unit=3,
    scrap_cost_per_unit=9,
)
```

Counts describe mutually exclusive unit outcomes. Unclassified units are reported rather than assumed to be good or scrap. Rework and scrap costs are incremental values supplied by the caller.

## 4. Defect Pareto analysis

```python
from hx3d_print_toolkit import DefectObservation, analyze_defect_pareto

pareto = analyze_defect_pareto([
    DefectObservation("stringing", 18, 24),
    DefectObservation("layer_shift", 4, 100),
    DefectObservation("under_extrusion", 7, 40),
])
```

Duplicate defect codes (case-insensitive) are aggregated. Results are ranked by occurrence count and include cumulative occurrence and cost percentages, so teams can choose whether to prioritize frequency or financial impact.

## 5. Post-processing and finishing cost

```python
from hx3d_print_toolkit import FinishingStep, calculate_finishing_cost

finishing = calculate_finishing_cost(
    quantity=25,
    steps=[
        FinishingStep("Sanding", 3, 35, setup_minutes_per_batch=10,
                      consumables_per_unit=.75),
        FinishingStep("Assembly", 2, 30, setup_minutes_per_batch=5),
    ],
)
```

Each step supports labor minutes per unit, setup minutes per batch, hourly labor rate, consumables per unit, and batch consumables.

## 6. Packaging cost

```python
from hx3d_print_toolkit import PackagingComponent, calculate_packaging_cost

packaging = calculate_packaging_cost(
    order_quantity=25,
    packages_per_order=1,
    components=[
        PackagingComponent("Mailer box", 1, 2.5, waste_percent=5),
        PackagingComponent("Label", 1, .35),
        PackagingComponent("Protective wrap", 1.5, .20),
    ],
    packing_minutes_per_package=2,
    labor_rate_per_hour=30,
)
```

Component usage and optional waste are estimated per package; packaging labor is calculated separately. This is a cost model, not a carrier rate or shipping quote.

## 7. Shift capacity assessment

```python
from hx3d_print_toolkit import assess_shift_capacity

capacity = assess_shift_capacity(
    days=5, shifts_per_day=2, hours_per_shift=8,
    break_minutes_per_shift=30, printers=4, operators=2,
    maintenance_hours_per_printer=3,
    demand_printer_hours=250, demand_operator_hours=130,
)
```

The report compares machine hours and operator hours separately, then identifies which resource is limiting. Break time is removed from both shift capacities; maintenance is deducted from printer capacity only.

## 8. Single-printer dispatch queue

```python
from hx3d_print_toolkit import PrintQueueJob, schedule_print_queue

schedule = schedule_print_queue([
    PrintQueueJob("JOB-101", 4.5, release_hour=0, due_hour=12, priority=4,
                  material_key="PLA Black"),
    PrintQueueJob("JOB-102", 2.0, release_hour=2, due_hour=8, priority=5,
                  material_key="PETG White"),
])
```

At each decision point the printer selects among released jobs by highest priority (1–5), then earliest due time. It reports waits, finishes, tardiness, and missed deadlines. Jobs are non-preemptive. This is a deterministic dispatch heuristic, not an optimal multi-printer scheduler; changeover time and machine compatibility are not inferred.

## 9. Printer total cost of ownership

```python
from hx3d_print_toolkit import PrinterOwnershipProfile, compare_printer_ownership_costs

comparison = compare_printer_ownership_costs([
    PrinterOwnershipProfile(
        "Printer A", purchase_price=2500, resale_value_after_period=600,
        period_years=3, annual_maintenance_cost=120, annual_print_hours=900,
        power_watts=150, electricity_price_per_kwh=.30,
    ),
    PrinterOwnershipProfile(
        "Printer B", purchase_price=3200, resale_value_after_period=900,
        period_years=3, annual_maintenance_cost=80, annual_print_hours=900,
        power_watts=110, electricity_price_per_kwh=.30,
    ),
], currency_code="AED")
```

The period-end resale value is an explicit forecast. Total ownership cost includes purchase outlay, maintenance, electricity, other fixed costs, and the resale credit. Financing, tax, repairs not entered, and depreciation accounting are not inferred.

## 10. Make versus buy

```python
from hx3d_print_toolkit import compare_make_or_buy

decision = compare_make_or_buy(
    quantity=100,
    in_house_fixed_cost=180,
    in_house_variable_cost_per_unit=4.25,
    outsource_unit_price=5.10,
    outsource_shipping_cost=35,
    outsource_quality_check_cost=20,
)
```

The report compares internal setup plus variable cost against an external unit quote plus shipping and quality inspection. Break-even quantity is reported only when a positive crossover exists. Lead time, available capacity, equivalence of quality, taxes, and supplier risk remain decision inputs outside this calculation.

## General limits

All monetary inputs within one comparison must use the same currency. Round only when formatting for a customer or accounting workflow. These tools are calculation APIs; the library does not place orders, alter stock, connect to machines, or promise actual production outcomes.
