# Advanced quality, materials, and business workflows

This release adds small, dependency-free planning and analysis functions. Every input is supplied by the caller. The toolkit does not connect to printers, suppliers, shipping providers, payment gateways, or carbon-factor databases.

## Dimensional quality

- \`inspect_dimensions\` compares each measured dimension with its own positive and negative tolerance.
- \`calculate_shrink_compensation\` estimates separate X, Y, and Z model dimensions from shrink percentages measured by the user. The result is a mathematical estimate, not a material preset.
- \`estimate_calibration_adjustment\` reports command-minus-measurement offsets and error spread by axis. It does not write firmware steps or modify a printer.
- \`calculate_tolerance_stack_up\` reports worst-case and root-sum-square (RSS) ranges. RSS is a statistical approximation and should not replace a drawing's required worst-case tolerance analysis.
- \`calculate_finite_lot_detection_probability\` computes the exact probability of detecting at least one defect when sampling without replacement from a finite lot with a known defective count. It is not an AQL acceptance plan.

## Materials and spools

- \`assess_spool_sufficiency\` adds requested filament, purge allowance, and a percentage reserve before comparing with available mass.
- \`allocate_spool_stock\` reserves caller-listed spool grams against jobs in the supplied order. Material names are exact-match keys; no barcode, RFID, or physical spool sensor is involved.
- \`compare_material_substitution\` compares material price plus user-entered process adjustments. It does not establish strength, temperature, food-contact, chemical, or printer compatibility.
- \`calculate_material_carbon_footprint\` applies user-provided kg CO2e/kg and kg CO2e/kWh factors. Results inherit the quality, geography, and scope of those factors.

## Production planning

- \`pack_rectangular_parts\` uses a sequential shelf heuristic for rectangular XY footprints. It ignores mesh shape, brims, supports, collision checks, keep-out zones, and Z-height. A reported placement is only a preliminary layout candidate.
- \`calculate_plate_area_utilization\` is an area ratio only; it does not prove geometric fit.
- \`calculate_assembly_cost\` combines bill-of-materials quantities, labor, setup, and other costs.
- \`analyze_process_bottleneck\` compares stage capacities using available time, parallel resources, uptime, yield, and cycle time. It assumes the supplied stages are sequential and comparable in good units.
- \`plan_production_batches\` applies the maximum batch size and optional time budget to split a total quantity.
- \`estimate_delivery_buffer\` uses a nearest-rank percentile from historical lead times. It is a planning statistic, not a carrier promise.
- \`analyze_supplier_performance\` calculates transparent on-time, fill, accepted-quality, and weighted metrics from caller-entered counts.
- \`prioritize_production_orders\` ranks by an explicit urgency formula and caller-assigned priority; it does not auto-dispatch jobs.
- \`analyze_wip_age\` flags work in progress against expected cycle-time ratios.

## Commercial and energy analysis

- \`analyze_cost_sensitivity\` evaluates a bounded grid of selling-price and cost changes with percentage and fixed fees. It excludes tax unless the caller includes tax in the base assumptions.
- \`calculate_cost_of_quality\` totals the separately entered scrap, rework, internal failure labor, returns, and warranty categories. Avoid entering the same cost twice in overlapping categories.
- \`calculate_idle_energy\` estimates standby energy separately from active print energy; avoid double-counting it in another machine-energy total.
- \`plan_payment_milestones\` validates that milestone percentages sum to 100% and returns amounts with relative due days. It does not process payments.
- \`analyze_order_service_level\` compares promised and actual durations in the supplied history.
- \`calculate_economic_order_quantity\` implements the classical EOQ model using constant annual demand, fixed order cost, and annual holding cost per unit. It does not model supplier price breaks, capacity limits, expiry, or stochastic demand.

All monetary amounts must use the same currency within each calculation. The library does not infer currencies, exchange rates, technical material equivalence, machine compatibility, carrier commitments, tax treatment, or actual emissions factors.
