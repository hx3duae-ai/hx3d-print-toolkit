# Measured Energy Meter Readings

The core package accepts readings supplied by the caller. It does not connect to smart plugs, meters, printers, or cloud services.

Use cumulative watt-hour readings from the same meter before and after a print. Timestamps must be timezone-aware. A lower ending counter is treated as an ambiguous reset unless a known counter rollover boundary is explicitly supplied.

```python
from datetime import datetime, timezone
from hx3d_print_toolkit import (
    EnergyMeterReading,
    compare_energy_meter_readings,
)

start = EnergyMeterReading(
    value_wh=1200,
    recorded_at=datetime(2026, 12, 30, 8, tzinfo=timezone.utc),
)
end = EnergyMeterReading(
    value_wh=1950,
    recorded_at=datetime(2026, 12, 30, 13, tzinfo=timezone.utc),
)

report = compare_energy_meter_readings(
    start,
    end,
    baseline_kwh=0.70,
)
print(report.to_dict())
```

The example reports 0.75 kWh measured over five hours (150 W average), with a 0.05 kWh / approximately 7.14% increase over the supplied baseline.

## Important boundaries

- `value_wh` is a cumulative counter reading in watt-hours, not instantaneous watts.
- The function never guesses a missing measurement or substitutes zero.
- `counter_rollover_wh` is only for a known meter counter boundary; do not use it to hide an unexplained reset.
- `reading_quality` distinguishes meter readings, device-reported readings, and mixed sources.
- The optional baseline is a comparison reference, not a replacement for actual energy.
- Electricity price and cost are intentionally separate: apply the applicable tariff to measured kWh using the job's frozen tariff assumptions. `calculate_print_cost` now accepts `measured_energy_kwh`; when present, it takes precedence over the watts × hours estimate and records `energy_source='measured'`. Without it, the existing estimate remains unchanged and is labelled `estimated`.
- No automatic timezone conversion, device discovery, network access, or hardware writes occur.
