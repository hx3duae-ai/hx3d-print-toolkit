# Costing and Production Intelligence — 110-Task Roadmap

This is a new 110-task programme built on the existing toolkit. It is intentionally an **extension and verification roadmap**, not a claim that every item is new: before implementing any task, inspect the public API and tests to avoid duplicating existing capabilities. Existing calculators remain backward-compatible. No database, network calls, automatic FX conversion, or new runtime dependency is assumed.

## Delivery rules

- Keep calculations deterministic, unit-explicit, and currency-explicit.
- Preserve existing public APIs; additions should be additive.
- Never treat missing prices or measurements as zero.
- Distinguish measured, user-entered, estimated, and source-reference values.
- Keep original job inputs and historical quotes reproducible.
- Validate with focused tests, the full Python 3.10–3.14 matrix, wheel build/install, and platform smoke tests where relevant.
- Real hardware integrations remain opt-in and must not be simulated as completed.

## A. Electricity tariffs and billing accuracy (1–10)

- [ ] 1. Add a typed tariff model that distinguishes household, commercial, industrial, and custom tariffs.
- [ ] 2. Support multiple tariff components (energy, fuel surcharge, delivery, and other per-kWh charges).
- [ ] 3. Support fixed monthly charges separately from variable per-kWh charges.
- [ ] 4. Support tiered/block tariffs with explicit inclusive/exclusive boundaries.
- [ ] 5. Support time-of-use periods with local weekday, weekend, and holiday schedules.
- [ ] 6. Validate overlapping, missing, and contradictory tariff periods.
- [ ] 7. Add effective-from/effective-until dates and reject ambiguous active tariff selection.
- [ ] 8. Add provider/utility metadata without assuming one provider per country.
- [ ] 9. Add tariff provenance and confidence labels; never present household references as business quotes.
- [ ] 10. Add bill-reconciliation examples and tests for fixed plus variable charges.

## B. Measured electricity and energy sessions (11–20)

- [ ] 11. Add an immutable energy-meter reading model with unit and timestamp.
- [ ] 12. Calculate kWh from cumulative meter readings and detect counter resets.
- [ ] 13. Calculate energy from start/end watt-hour readings with rollover safeguards.
- [ ] 14. Support measured kWh as the preferred source over estimated watts × hours.
- [ ] 15. Add a clear measurement-quality label (metered, device-reported, estimated).
- [ ] 16. Model warm-up, active print, idle, and cooldown energy as separate phases.
- [ ] 17. Calculate energy cost across multiple time-of-use tariff windows.
- [ ] 18. Detect implausible negative, non-finite, or physically extreme readings.
- [ ] 19. Compare measured energy with a baseline and report absolute/percentage variance.
- [ ] 20. Add tests proving missing readings never silently become zero consumption.

## C. Filament spool inventory precision (21–30)

- [ ] 21. Add a stable spool identifier and optional human-readable label.
- [ ] 22. Track net filament grams separately from gross spool weight and tare.
- [ ] 23. Calculate remaining filament from gross weight minus known tare.
- [ ] 24. Support tare calibration records for different empty-spool types.
- [ ] 25. Track spool purchase price, shipping, tax, discounts, and landed cost separately.
- [ ] 26. Calculate cost per gram and per kilogram from net filament weight.
- [ ] 27. Track opened date, purchase date, supplier, and optional batch/lot number.
- [ ] 28. Add explicit spool status (sealed, opened, empty, quarantined, archived).
- [ ] 29. Prevent reservations from exceeding verified available grams.
- [ ] 30. Add inventory valuation methods with explicit method labels and test fixtures.

## D. Material cost and waste fidelity (31–40)

- [ ] 31. Model material price validity periods without rewriting historical job costs.
- [ ] 32. Support per-spool actual cost overrides while preserving catalogue/profile price.
- [ ] 33. Separate model, support, brim, purge, skirt, and calibration material quantities when supplied.
- [ ] 34. Add a documented policy for allocating purge-tower mass across multi-colour parts.
- [ ] 35. Calculate material waste from weighed scrap observations rather than a guessed percentage only.
- [ ] 36. Separate recoverable, recyclable, and non-recoverable waste categories.
- [ ] 37. Calculate multi-material costs using each spool's actual cost basis.
- [ ] 38. Add unit conversion helpers for grams, kilograms, metres, and millimetres with explicit density.
- [ ] 39. Validate density inputs and expose when a length-to-mass conversion is only an estimate.
- [ ] 40. Add regression tests for tiny jobs, high-value filament, and mixed currencies.

## E. Estimate versus actual job costing (41–50)

- [ ] 41. Define a print-job actuals record for actual duration, material, and energy.
- [ ] 42. Compare slicer-estimated grams with actual measured material consumption.
- [ ] 43. Compare estimated print time with elapsed machine time.
- [ ] 44. Compare estimated energy with measured kWh.
- [ ] 45. Produce a per-cost-category variance report with absolute and percentage differences.
- [ ] 46. Preserve the exact tariff, spool prices, and assumptions used when a job was completed.
- [ ] 47. Add partial-job and interrupted-job actuals without treating them as completed output.
- [ ] 48. Allocate shared setup and calibration consumption across a declared batch.
- [ ] 49. Calculate rolling actual-versus-estimate accuracy by printer and material.
- [ ] 50. Add tests for missing, partial, and contradictory actuals.

## F. Printer ownership and lifecycle costs (51–60)

- [ ] 51. Add acquisition-cost components (purchase, delivery, installation, and setup).
- [ ] 52. Support salvage/residual value and an explicit depreciation method.
- [ ] 53. Calculate depreciation per productive hour and per good unit.
- [ ] 54. Track maintenance parts and consumables as dated cost events.
- [ ] 55. Allocate nozzle, build plate, belts, filters, and other wear items by usage basis.
- [ ] 56. Separate scheduled maintenance downtime from unplanned failure downtime.
- [ ] 57. Calculate cost per available hour versus cost per productive hour.
- [ ] 58. Compare ownership, lease, and outsourced-print scenarios with consistent assumptions.
- [ ] 59. Add sensitivity analysis for machine life, utilization, and repair costs.
- [ ] 60. Document which lifecycle costs are already covered by existing hourly-cost APIs to prevent double counting.

## G. Failure, rework, and quality economics (61–70)

- [ ] 61. Classify failure reasons (adhesion, clog, material, geometry, power, operator, unknown).
- [ ] 62. Record failed-print material and energy independently from successful output.
- [ ] 63. Calculate reprint cost without counting the original failed attempt twice.
- [ ] 64. Separate scrap, rework, repair, and customer-return dispositions.
- [ ] 65. Calculate first-pass yield and rolled throughput yield from explicit counts.
- [ ] 66. Estimate expected failure reserve from historical data with sample-size warnings.
- [ ] 67. Compare failure rates by printer, material, profile, and time window.
- [ ] 68. Add confidence intervals or clearly labelled uncertainty for small samples.
- [ ] 69. Track quality-inspection and finishing effort as distinct job costs.
- [ ] 70. Add end-to-end tests proving quality costs reconcile to the job total.

## H. Customer quotes and commercial pricing (71–80)

- [ ] 71. Add a quote snapshot that freezes all assumptions and line-item inputs.
- [ ] 72. Support quote validity dates and explicit expiration status.
- [ ] 73. Separate internal cost, target price, quoted price, and final invoiced price.
- [ ] 74. Support minimum order/setup charges without hiding them in unit cost.
- [ ] 75. Support quantity breaks with per-tier cost and margin checks.
- [ ] 76. Add explicit rounding policies per ISO currency minor unit.
- [ ] 77. Add discount allocation across eligible and ineligible line items.
- [ ] 78. Calculate payment fees, tax, and shipping with clear included/excluded flags.
- [ ] 79. Add quote comparison against actual completed order profitability.
- [ ] 80. Add Arabic/English quote examples with RTL-safe numeric and currency formatting.

## I. Batch and printer-farm execution economics (81–90)

- [ ] 81. Allocate shared plate setup, purge, and calibration costs across batch output.
- [ ] 82. Calculate per-good-unit cost when a plate contains mixed quantities and failures.
- [ ] 83. Support machine/material compatibility constraints in farm allocation.
- [ ] 84. Include due dates and setup/changeover penalties in job allocation scoring.
- [ ] 85. Add a shift/calendar-aware capacity model with explicit timezone.
- [ ] 86. Compare energy cost across alternative printer assignments and tariff periods.
- [ ] 87. Calculate bottleneck cost impact when one production stage is constrained.
- [ ] 88. Model batch splitting overhead and minimum economical batch size.
- [ ] 89. Report unallocated work and the reason it could not be scheduled.
- [ ] 90. Add deterministic schedule fixtures for ties, capacity limits, and incompatible materials.

## J. Reports, traceability, and exports (91–100)

- [ ] 91. Add a normalized cost ledger with stable category codes.
- [ ] 92. Generate a complete per-job cost breakdown with source labels for every input.
- [ ] 93. Export cost ledger rows to CSV with stable column order and explicit encoding.
- [ ] 94. Export a machine-readable JSON report with a versioned schema.
- [ ] 95. Add report schema versioning and backwards-compatible parsing tests.
- [ ] 96. Include calculation assumptions and rounding policy in exported reports.
- [ ] 97. Add privacy-safe redaction for customer and supplier identifiers in diagnostic exports.
- [ ] 98. Add deterministic report hashes for audit and comparison.
- [ ] 99. Reconcile subtotals, taxes, fees, and totals with invariant checks.
- [ ] 100. Add golden report fixtures for Arabic, English, and mixed-currency scenarios.

## K. Integration, reliability, and release readiness (101–110)

- [ ] 101. Define a provider-neutral import contract for energy-meter CSV data.
- [ ] 102. Add strict CSV parsing with encoding, delimiter, and malformed-row diagnostics.
- [ ] 103. Add a read-only adapter contract for printer telemetry; no device writes.
- [ ] 104. Keep vendor-specific telemetry adapters optional and dependency-free at core.
- [ ] 105. Add property-based or generated tests for arithmetic boundaries and invariants.
- [ ] 106. Add fuzz cases for malformed tariff schedules, spool weights, and meter counters.
- [ ] 107. Add performance benchmarks for large spool inventories and job histories.
- [ ] 108. Add public API compatibility tests for all new models and functions.
- [ ] 109. Add a complete costing workflow example from spool receipt to actual job closeout.
- [ ] 110. Publish a release-readiness checklist covering docs, tests, licensing, and reproducible builds (without publishing automatically).

## Completion policy

A task is complete only when its implementation, focused tests, documentation, and full relevant CI validation are present. A checklist item or plan alone is not implementation. Hardware-specific items require real opt-in evidence and must remain marked unverified until tested on the named device.
