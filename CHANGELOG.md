# Changelog

All notable project changes are documented here.

## Unreleased

### Added

- Machine usage cost per print hour, intended for user-estimated depreciation, maintenance, and wear.
- Cost-per-item calculation for identical items produced in one print job.
- Target gross profit-margin pricing as an alternative to cost-plus markup.
- Validation for positive integer quantities and target margin values below 100%.
- Tests for machine-cost overflow, margin calculations, conflicting pricing modes, and backward-compatible CostBreakdown initialization.

### Improved

- Cost model documentation now explains each formula and distinguishes markup from gross profit margin.
- Usage example demonstrates machine usage cost, quantity, and per-item cost.
- Existing callers can continue constructing CostBreakdown with its original seven positional values.
