# Changelog

All notable project changes are documented here.

## Unreleased

### Added

- Machine usage cost per print hour, intended for user-estimated depreciation, maintenance, and wear.
- A machine hourly cost helper based on printer purchase price, residual value, expected lifetime print hours, and maintenance.
- Optional filament waste allowance applied to slicer-reported filament grams.
- Filament spool usage calculator with used grams, remaining grams, usage percentages, and proportional remaining material value.
- Multi-material and multi-color filament cost breakdowns, including per-material waste allowances.
- Electricity consumption in kWh in the cost breakdown.
- Optional caller-supplied tax calculation with separate tax amount and customer total.
- A JSON-friendly dictionary representation of cost reports.
- Cost-per-item calculation for identical items produced in one print job.
- Target gross profit-margin pricing as an alternative to cost-plus markup.
- Validation for positive integer quantities, machine-life assumptions, filament spool weights, and target margin values below 100%.
- Tests for machine-cost overflow, waste calculations, spool edge cases, multi-material calculations, margin calculations, tax handling, and report serialization.

### Improved

- Cost model documentation explains each formula and distinguishes markup from gross profit margin.
- Usage examples show machine hourly estimation, filament waste, spool tracking, multi-material jobs, energy reporting, tax, and per-item pricing.
- Existing callers can continue constructing CostBreakdown with its original seven positional values.
