# Validation engine

All validation helpers are read-only. They do not change slicer settings or infer missing specifications.

## Print settings

```python
from hx3d_print_toolkit import (
    parse_slicer_config, extract_printer_profile, extract_filament_profile,
    validate_print_configuration,
)
printer = extract_printer_profile(parse_slicer_config(open("printer.ini").read()))
filament = extract_filament_profile(parse_slicer_config(open("filament.ini").read()))
report = validate_print_configuration(
    printer=printer, filament=filament, layer_height_mm=0.2,
    nozzle_temperature_c=205, bed_temperature_c=60,
    build_volume_mm=(120, 100, 80),
)
print(report.status, report.to_dict())
```

Only explicitly supplied profile values are used. Missing density, temperature, dimensions, or diameters are not guessed. A nozzle temperature outside a supplied filament range and a model exceeding supplied printer dimensions are critical. Bed-temperature deviations are warnings. Layer height above nozzle diameter is a labelled heuristic warning only.

## Cost checks

```python
from hx3d_print_toolkit import validate_cost_assumptions, validate_cost_breakdown
assumptions = validate_cost_assumptions({
    "filament_waste_percent": 5, "slicer_includes_waste": True,
})
if assumptions.blocks_calculation:
    raise ValueError(assumptions.to_dict())

integrity = validate_cost_breakdown(cost_report)
print(integrity.to_dict())
```

The caller must explicitly declare whether waste or tax is already included. The toolkit cannot infer double-counting from a final total. Electricity overlap is a warning; declared duplicate waste/tax and simultaneous markup plus target margin are critical.

## Severity

- **Critical:** blocks calculation when an explicit incompatibility or double-counting condition is detected.
- **Warning:** requires review but does not block.
- **Info:** reserved for non-blocking observations.
- **Passed:** no findings among checks with sufficient data; not a safety certification.

Built-in checks are limited and labelled. They do not replace manufacturer guidance, slicer validation, firmware checks, or a physical test print.
