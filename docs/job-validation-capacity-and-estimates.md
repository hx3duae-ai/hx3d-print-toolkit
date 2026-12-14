# Job validation, production capacity, and estimate comparison

## One-call print-job validation

Use `validate_print_job` to combine the existing profile checks, caller-declared financial assumptions, and cost-report arithmetic integrity checks into one report:

```python
from hx3d_print_toolkit import validate_print_job

report = validate_print_job(
    printer=printer_profile,
    filament=filament_profile,
    config=slicer_config,
    layer_height_mm=0.2,
    nozzle_temperature_c=205,
    bed_temperature_c=60,
    build_volume_mm=(120, 100, 80),
    cost_assumptions={
        "filament_waste_percent": 5,
        "slicer_includes_waste": False,
        "tax_percent": 5,
        "tax_already_included": False,
    },
    cost_report=cost_breakdown,
)
if report.blocks_calculation:
    raise ValueError(report.to_dict())
```

The combined report retains separate configuration, assumption, and arithmetic subreports. It does not invent missing printer or material specifications. A clean report means only that the supplied data passed the checks that could be performed; it is not a print-safety certification.

## Delivery-window capacity check

`assess_production_capacity` compares a `BatchPlan` elapsed-time estimate with a delivery window supplied by the caller:

```python
from hx3d_print_toolkit import plan_production_batch, assess_production_capacity

plan = plan_production_batch(
    requested_items=40,
    items_per_plate=4,
    print_hours_per_plate=3,
    printers_available=2,
    failure_reserve_percent=5,
)
capacity = assess_production_capacity(
    plan,
    target_working_days=3,
    working_hours_per_day=8,
)
print(capacity.to_dict())
```

The result includes available elapsed hours, utilization, remaining hours, deadline shortfall, and whether the target window is met. It is a capacity estimate, not a shift-aware scheduler. It does not model staggered starts, maintenance, staffing, material changes, or different printer speeds.

## Slicer estimate versus G-code analysis

`compare_print_estimates` checks slicer-provided filament mass and time against values extracted from G-code:

```python
from hx3d_print_toolkit import analyze_gcode, compare_print_estimates

analysis = analyze_gcode(
    gcode_text,
    filament_density_g_cm3=1.24,  # use the actual material density
)
comparison = compare_print_estimates(
    analysis,
    slicer_filament_grams=32.5,
    slicer_time_seconds=7200,
    tolerance_percent=5,
)
print(comparison.to_dict())
```

A metric is omitted when the G-code analysis cannot provide it. Filament mass requires an explicitly supplied density, and time requires recognized time metadata. Differences are diagnostic signals, not proof that either source is correct.

## Blocking policy

Critical findings block; warnings remain reviewable and do not block. All three additions are read-only and preserve the existing calculator and parser APIs.
