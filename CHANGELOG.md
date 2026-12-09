# Changelog

All notable project changes are documented here.

## Unreleased

### Added

- Machine usage cost per print hour, intended for user-estimated depreciation, maintenance, and wear.
- Cost-per-item calculation for identical items produced in one print job.
- Validation for positive integer quantities.
- Tests for machine-cost overflow and backward-compatible CostBreakdown initialization.

### Improved

- Cost model documentation now explains each formula and warns against counting electricity twice.
- Usage example now demonstrates machine usage cost, quantity, and per-item cost.
- Existing callers can continue constructing CostBreakdown with its original seven positional values.

### Validation

- The complete local unittest suite passes 18 tests.
- GitHub Actions validation for this update is pending.