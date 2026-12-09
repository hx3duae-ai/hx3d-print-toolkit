# Changelog

All notable project changes are documented here.

## Unreleased

### Added

- Machine usage cost per print hour, intended for user-estimated depreciation, maintenance, and wear.
- A machine hourly cost helper based on printer purchase price, residual value, expected lifetime print hours, and maintenance.
- Optional filament waste allowance applied to slicer-reported filament grams.
- Filament spool usage calculator with used grams, remaining grams, usage percentages, and proportional remaining material value.
- Multi-material and multi-color filament cost breakdowns, including per-material waste allowances.
- Binary and ASCII STL analysis with triangle counts, degenerate triangle counts, surface area, volume estimate, and bounding-box dimensions.
- Electricity consumption in kWh in the cost breakdown.
- Optional caller-supplied tax calculation with separate tax amount and customer total.
- JSON-friendly dictionary representations for cost, material, and STL reports.
- Cost-per-item calculation for identical items produced in one print job.
- Target gross profit-margin pricing as an alternative to cost-plus markup.
- Validation for quantities, machine-life assumptions, filament spool weights, pricing inputs, and malformed STL geometry.
- Tests for machine-cost overflow, waste calculations, spool edge cases, multi-material calculations, margin calculations, tax handling, report serialization, and STL parsing.

### Improved

- Cost model documentation explains each formula and distinguishes markup from gross profit margin.
- Usage examples cover machine depreciation, filament waste, spool tracking, multi-material jobs, energy reporting, tax, per-item pricing, and STL analysis.
- Existing callers can continue constructing CostBreakdown with its original seven positional values.
