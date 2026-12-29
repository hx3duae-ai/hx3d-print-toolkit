# Changelog

All notable project changes are documented here.

## Unreleased

### Added

- Added an optional external slicer adapter with shell-free invocation, version detection, timeouts, profile/source protection, atomic G-code output, and artifact checks for modal G-code units/modes, per-tool extrusion, travel moves, command statistics, start/end markers, layer markers, modal XYZ bounds, per-tool extrusion and retraction accounting, build-volume checks, SHA-256 checksums, and reproducible QA bundles. Added a 60-task slicer QA roadmap and focused fake-slicer integration tests.

- Added BVH-accelerated triangle self-intersection diagnostics with SAT narrow phase, coplanar overlap handling, adjacency filtering, scale-aware tolerances, and vertex-link/bow-tie topology analysis. See `docs/advanced-mesh-topology.md`.

- Advanced 3MF geometry inspection for core mesh resources, nested component transforms, build instances, world-space bounds, unit normalization, topology diagnostics, and mesh statistics.
- Added a conservative STL mesh-repair engine with copy-only repairs, configurable vertex welding, degenerate/duplicate face removal, component-wise winding correction, optional guarded triangular-hole filling, and before/after repair reports.
- Added sampled wall-thickness estimation, overhang/thin-feature risk flags, six axis-aligned build-orientation checks, and minimal GLB preview export.
- Added per-shell topology analysis, face/vertex normals, triangle edge-ratio and angle metrics, boundary-loop extraction, vertex valence, edge-incidence summaries, surface/volume centroids, and safe mesh transforms.
- Added 24 focused mesh-engine tests covering repair safety, STL round trips, guarded hole filling, shell orientation, topology metrics, transforms, wall-thickness estimates, risk flags, and GLB container structure.

- Added build-volume fit checks, geometry report comparisons, and aggregate mesh-quality summaries for 3MF files.
- Added 24 focused 3MF geometry tests covering transforms, units, nested components, topology findings, invalid references, and build-volume checks.
- JSON and CSV report serialization now recursively supports dataclass instances, including nested dataclasses and sequences, while retaining custom to_dict() support.
- A PEP 561 py.typed marker is included in built distributions for inline type information.
- Continuous integration now builds and installs the wheel, verifies the typing marker, compiles source/tests, and then runs the full test suite.
- Public API contract tests verify every __all__ entry is importable and that no duplicate public names are declared.
- Numeric validation in new workflow modules now converts oversized integers into clear ValueError responses rather than leaking float-conversion OverflowError.
- Dimensional inspection against caller-defined asymmetric tolerances, plus directional shrink compensation estimates.
- Axis-wise calibration offset summaries from supplied commanded and measured dimensions.
- Worst-case and root-sum-square tolerance stack-up for assembled parts.
- Exact finite-lot random-sampling probability of detecting at least one known defective unit.
- Spool sufficiency checks including purge and reserve grams, plus exact-material spool allocation across jobs.
- Material substitution cost comparisons that intentionally avoid declaring technical compatibility.
- Material and electricity carbon-footprint estimates from explicitly supplied emission factors.
- Shelf-heuristic rectangular part placement and area-only build-plate utilization estimates, with limitations stated.
- Assembly bill-of-materials costing including labor, setup, and other costs.
- Sequential process bottleneck analysis using available hours, parallel resources, uptime, yield, and cycle time.
- Production batch splitting under maximum quantity and optional available-time constraints.
- Historical delivery-buffer estimation using a selected nearest-rank percentile.
- Supplier performance scoring from on-time orders, received quantities, accepted units, and explicit weights.
- Production order priority ranking using due-time urgency and caller-defined customer priority.
- Work-in-progress age monitoring against expected cycle-time ratios.
- Price/cost sensitivity grids with selling fees and profit-margin outputs.
- Cost-of-poor-quality summaries separating internal and external failure costs.
- Standby printer energy cost and emissions estimates.
- Order payment milestone planning with validated 100% allocation.
- Order service-level reporting for promised versus actual fulfillment duration.
- Classical economic order quantity calculations with annual ordering and holding-cost estimates.

- Return disposition cost analysis for refunds, shipping, inspection, restocking, rework, scrap, and salvage credits.
- Warranty reserve estimation using supplied claim frequency, parts/labor/shipping costs, and contingency.
- Product portfolio profitability ranking by contribution and operating profit.
- Weighted-moving-average demand forecasts with optional explicit trend adjustment.
- Lead-time reorder policy with reservations, safety stock, whole-spool ordering, and minimum order quantity.
- Material inventory valuation with weighted-average costing and FIFO issue estimates.
- Planned-versus-actual material usage variance by material and price.
- Material waste-source aggregation and cost-based Pareto ranking.
- Auxiliary production-process energy and electricity costing.
- Printer reliability metrics for MTBF, MTTR, availability, repair costs, and failure rates.
- Multi-printer greedy dispatch by compatibility tags, priority, release time, and due date.
- Material/color changeover cost estimation for purge waste and operator time.
- Sequential production lead-time estimation including queue and non-working delays.
- Dimensional and billable shipping weight calculation using explicit carrier divisor and rounding.
- Shipping provider quote comparison from caller-entered cost and delivery inputs.
- Activity-based allocation of shared overhead across products.
- Stacked payment gateway and marketplace fee calculation.
- Minimum selling-price solver after fixed fees, percentage fees, target margin, and tax presentation.
- Sales-period trend reporting for revenue, costs, profit, margins, and growth.
- Quality-inspection sample size, labor cost, and illustrative defect-detection probability planning.

- Preventive maintenance planning by cumulative print hours with due/overdue status, estimated service cost, and downtime.
- Downtime impact estimates for production at risk, contribution margin impact, and overtime recovery.
- Production yield metrics for first-pass success, rework, scrap, unclassified output, and quality loss costs.
- Defect Pareto analysis by occurrence frequency and estimated loss cost, including cumulative percentages.
- Post-processing and finishing cost breakdowns for per-unit labor, batch setup time, and consumables.
- Packaging bill-of-materials and packing-labor costing with component waste allowances.
- Shift capacity assessment separating printer-hour and operator-hour bottlenecks.
- Single-printer release/priority/due-time queue dispatch with idle time, waiting, and late-job reporting.
- Printer total-cost-of-ownership comparison including purchase price, period-end resale value, maintenance, energy, and other fixed costs.
- Make-or-buy comparison of in-house fixed/variable cost against outsourced landed quote and quality-check cost.

- Per-printer profitability comparison for an identical print job, including machine-hour cost, estimated electricity, payment fees, profit, and profit per print hour.
- Printer utilization and fleet energy reporting with maintenance downtime, idle hours, over-capacity hours, and electricity estimates.
- Supplier landed-cost comparison for filament offers, including whole spools, minimum order quantities, bulk discounts, shipping, surplus stock, and effective cost per kg.
- Filament replenishment planning from demand, on-hand stock, reservations, safety stock, spool sizes, and supplier minimum order quantities.
- Material/color spend aggregation across products with per-material grams, waste, product coverage, spend, and effective cost per kg.

- Customer-safe quotation views built from order reports, with caller-managed reference, validity, status, terms, and notes; internal costs and profit are excluded.
- Strict quantity discount tiers with highest-qualifying-tier selection and discount validation.
- Planned-versus-actual production cost and revenue variance reports, including profit impact.
- Per-product/per-material order aggregation that reuses existing multi-material cost breakdowns.

- Multi-product order costing with expected failed-attempt reserve, one-off sample costs, discounts, packaging, shipping, labor overhead, payment fees, tax, and order-level profit reporting.
- Prototype/sample cost amortization over expected sales quantities, including partially allocated sample cost.
- Bounded pricing and production-volume scenario grids with payment-fee estimates, tax presentation, profit/margin ranking, and break-even quantities.
- Cost-first printer-farm hour allocation across multiple profiles with machine depreciation/maintenance, electricity estimates, and explicit unallocated-capacity reporting.

- Unified print-job validation that combines supplied printer/filament checks, declared financial assumptions, and cost-report arithmetic integrity into one structured report.
- Production delivery-window assessment with elapsed-time utilization, remaining capacity, and deadline shortfall.
- Slicer-versus-G-code estimate comparison for filament mass and print time, with caller-configurable tolerance and unavailable metrics left unset.

- Offline catalog of all 178 current ISO 4217 List One codes, with Arabic/English names and search by code or name; historical BGN was excluded after Bulgaria's 2026 euro adoption.
- Arabic RTL and English LTR report presentation, localized currency formatting, and explicit-rate conversion without automatic or guessed rates.

- Read-only validation engine for explicit printer/filament profile conflicts, build-volume limits, temperature ranges, and conservative layer-height heuristics.
- Cost-assumption diagnostics for declared duplicate waste, tax, electricity, and mutually exclusive markup versus target-margin pricing.
- Cost-report arithmetic integrity checks with structured findings and critical-only blocking.

- Read-only JSON and INI-style slicer configuration parsing, including conservative printer/filament profile extraction and raw setting comparison.

- Conservative G-code quality diagnostics with structured findings and configurable warning thresholds.
- Material-only filament cost comparison for a fixed required mass, including per-option waste.
- Production batch capacity planning for plate counts, parallel printer cycles, reserve quantities, and estimated working days.
- Dependency-free JSON report and CSV row exporters.

- Break-even quantity calculator and batch profit/loss projection with validated inputs and JSON-friendly reports.

- Like-for-like G-code cost comparison across printer profiles, including printer power, electricity, material properties, machine usage, labor, waste, markup, tax, and ranked savings.

- Dependency-free G-code inspection for common FDM linear moves, per-tool extrusion/retraction, layer and height metadata, filament volume/mass estimates, and slicer-reported time.
- G-code-to-cost integration that passes estimated filament mass and slicer time into the full pricing engine.
- Per-tool multi-material G-code pricing using independent material names, filament diameters, densities, prices, and waste allowances.

- Machine usage cost per print hour and a helper based on printer purchase price, residual value, expected lifetime print hours, and maintenance.
- Optional filament waste allowance applied to slicer-reported filament grams.
- Filament spool usage calculator with used grams, remaining grams, usage percentages, and proportional remaining material value.
- Multi-material and multi-color filament cost breakdowns, including per-material waste allowances and integration with full print pricing.
- Binary and ASCII STL analysis with triangle counts, degenerate triangle counts, surface area, volume estimate, and bounding-box dimensions.
- 3MF package inspection for core model metadata, units, object/mesh counts, build items, material groups, and component references.
- Electricity consumption in kWh in the cost breakdown.
- Optional caller-supplied tax calculation with separate tax amount and customer total.
- JSON-friendly dictionary representations for cost, material, STL, and 3MF reports.
- Cost-per-item calculation for identical items produced in one print job.
- Target gross profit-margin pricing as an alternative to cost-plus markup.
- Validation for quantities, machine-life assumptions, spool weights, pricing inputs, and malformed mesh/package data.
- Tests for calculation edge cases, spool and multi-material reports, STL parsing, and 3MF package inspection.

### Improved

- Cost documentation distinguishes markup from gross profit margin and explains tax handling.
- Usage examples cover machine depreciation, waste, spool tracking, multiple materials, energy use, tax, per-item pricing, STL analysis, and 3MF inspection.
- Existing callers can continue constructing CostBreakdown with its original seven positional values.
