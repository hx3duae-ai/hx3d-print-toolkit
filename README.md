# HX 3D Print Toolkit

Open-source tools for 3D printing developers.

HX 3D Print Toolkit is a Python library designed to help makers, developers, and 3D printing enthusiasts calculate printing costs and build useful tools for their 3D printing workflows.

## Features

- **Dimensional Inspection:** Check measured part dimensions against asymmetric caller-defined tolerances and identify failed dimensions.
- **Shrink Compensation:** Estimate directional X/Y/Z model-size compensation from measured material/process shrink percentages.
- **Calibration Offset Analysis:** Summarize command-versus-measurement offsets by axis without changing printer firmware.
- **Tolerance Stack-Up:** Calculate worst-case and root-sum-square ranges for assembled dimension chains.
- **Finite-Lot Sampling:** Calculate exact random-sample defect-detection probability without replacement for a known finite lot.
- **Spool Reservation and Allocation:** Allocate named spool stock to jobs by exact material name and expose uncovered grams.
- **Spool Sufficiency Check:** Include job demand, purge mass, and an explicit reserve before a print starts.
- **Material Substitution Economics:** Compare material price and process-cost differences without claiming materials are technically interchangeable.
- **Material Carbon Footprint:** Estimate filament and electricity emissions using factors explicitly supplied by the caller.
- **Measured Energy Meter Analysis:** Compare timezone-aware cumulative Wh readings, detect known counter rollover, calculate measured kWh and average watts, and report variance against an optional baseline. No device connection is performed by the core library. See [the energy meter guide](docs/energy-meter.md).
- **Worldwide Electricity Tariff Catalogue:** Select any of 249 ISO country/territory entries, prefill one of 141 published 2026 household USD/kWh references, and leave missing rates blank for manual entry or override. See [the global electricity rates guide](docs/country-electricity-rates.md).
- **Rectangular Plate Packing:** Try simple shelf-based XY placement and list unplaced rectangles; this is not a 3D mesh collision check.
- **Plate Area Utilization:** Estimate occupied XY footprint area as a percentage of usable build-plate area.
- **Assembly Costing:** Calculate component quantities, assembly labor, setup, and other costs per assembled unit.
- **Process Bottleneck Analysis:** Compare effective good-unit capacity across sequential print, finishing, QC, and assembly stages.
- **Production Batch Splitting:** Split order quantities using maximum batch sizes and optional per-batch time limits.
- **Delivery Buffer Estimation:** Use a selected nearest-rank percentile from historical lead-time samples as a planning buffer.
- **Supplier Performance Scoring:** Combine on-time delivery, received quantity, and accepted quality using explicit weights.
- **Production Order Prioritization:** Rank jobs transparently using due-time urgency and caller-assigned customer priority.
- **Work-in-Progress Age Monitoring:** Flag open jobs against expected cycle-time ratios using caller-defined thresholds.
- **Cost Sensitivity Grid:** Compare price and cost movement scenarios with variable and fixed selling fees.
- **Cost of Poor Quality:** Estimate scrap, rework, internal failure labor, returns, and warranty costs separately.
- **Idle Energy Costing:** Estimate standby electricity cost and emissions separately from active printing energy.
- **Payment Milestone Planning:** Split an order total into dated deposit and balance percentages that must sum to 100%.
- **Delivery Service-Level Analysis:** Compare actual versus promised order durations and summarize on-time delivery and delays.
- **Economic Order Quantity:** Calculate classical EOQ and the associated annual ordering/holding-cost balance.

- **Preventive Maintenance Planning:** Identify service tasks due/overdue from printer print-hour meter readings and estimate immediate service cost/downtime.
- **Downtime Impact:** Estimate output and contribution at risk and the recovery possible through overtime.
- **Production Yield Analysis:** Calculate first-pass yield, final yield, rework, scrap, unclassified units, and quality-loss cost.
- **Defect Pareto Analysis:** Rank defect categories by count and estimated cost with cumulative percentages.
- **Finishing Costing:** Calculate post-processing labor, batch setup time, and consumable costs per unit.
- **Packaging Costing:** Estimate boxes, labels, protection, packaging waste, packing labor, and cost per order.
- **Shift Capacity Planning:** Compare printer-hour and operator-hour demand against shift calendars and maintenance.
- **Single-Printer Queue Scheduling:** Dispatch released jobs by priority and due time with waiting and deadline metrics.
- **Printer Total Cost of Ownership:** Compare purchase, resale value, maintenance, electricity, and fixed costs per productive hour.
- **Make-or-Buy Analysis:** Compare internal setup/variable costs against outsourced unit pricing, shipping, and inspection.
- **Returns Impact Calculator:** Estimate refunds, reverse shipping, inspection, restocking, rework, scrap, and salvage credits.
- **Warranty Reserve:** Estimate expected warranty claims and reserve costs from supplied historical claim rates.
- **Product Profitability Portfolio:** Rank products by operating profit and contribution margin using supplied sales/cost data.
- **Demand Forecasting:** Weighted moving-average demand forecasts with an explicit trend factor.
- **Lead-Time Reorder Policy:** Calculate reorder points and suggested spool purchases from usage, supplier lead time, reservations, and safety stock.
- **Inventory Valuation:** Report weighted-average stock value and FIFO issue/remaining value across material lots.
- **Material Consumption Variance:** Compare planned and actual filament grams and cost by material.
- **Waste Source Analysis:** Rank support, purge, and failure waste by grams and estimated cost.
- **Auxiliary Process Energy:** Estimate dryer, curing, and other process-stage kWh and electricity cost.
- **Printer Reliability Metrics:** Calculate MTBF, MTTR, availability, repair cost per operating hour, and failure rates.
- **Multi-Printer Job Dispatch:** Greedy assignment to compatible printer capabilities with release times and deadline reporting.
- **Material Changeover Costing:** Estimate transition time, purge filament, and operator costs by material sequence.
- **Production Lead-Time Estimate:** Combine sequential work stages, queue waits, and non-working delays.
- **Dimensional Shipping Weight:** Calculate volumetric/billable weight using caller-supplied carrier divisors and rounding.
- **Shipping Quote Comparison:** Compare entered carrier offers by total cost and delivery estimate.
- **Activity-Based Overhead Allocation:** Allocate shared costs proportionally by explicit product drivers.
- **Fee Stack Calculator:** Combine payment-gateway and marketplace percentage/fixed transaction fees.
- **Minimum Price Floor:** Solve a pre-tax selling price that preserves target margin after variable fee layers.
- **Sales Trend Analysis:** Summarize period revenue, costs, profit, margin, and first-to-last growth.
- **Quality Inspection Planning:** Estimate sampling effort/cost and an illustrative defect-detection probability.
- **Print Cost Calculator:** Calculate material, electricity, labor, machine usage, and additional costs.
- **Printer Profitability Comparison:** Compare the profit of the same print job across printers using their machine-hour and electricity costs.
- **Printer Utilization and Energy:** Report fleet utilization, maintenance downtime, idle/over-capacity hours, kWh, and electricity cost.
- **Supplier Landed-Cost Comparison:** Compare whole-spool supplier offers including bulk discounts, minimum orders, shipping, delivered outlay, and landed cost per kg.
- **Filament Replenishment Planning:** Plan purchases from stock, reservations, demand, safety stock, spool sizes, and minimum order quantities.
- **Material/Color Spend Summary:** Consolidate filament, waste, and costs by exact material/color name across order products.
- **Customer Quotations:** Create customer-safe quote payloads from internal order reports without exposing production costs or profit.
- **Wholesale Quantity Tiers:** Apply validated, non-stacking quantity discounts using the highest qualifying tier.
- **Planned vs Actual Analysis:** Compare planned and actual costs/revenue and report overspend, underspend, and profit impact.
- **Per-Product Material Analysis:** Aggregate filament usage and cost by product and material/color using existing breakdowns.
- **Multi-Product Order Costing:** Calculate orders with multiple product lines, expected failed-print reserve, prototype/sample costs, discounts, packaging, shipping, labor overhead, payment fees, tax, and net profit.
- **Sample Cost Amortization:** Spread one-off prototype costs over expected sales and track the portion allocated to actual units.
- **Pricing and Volume Scenarios:** Compare up to 500 price/quantity combinations with payment fees, tax estimates, profit, margin, and break-even quantities.
- **Printer-Farm Cost Allocation:** Allocate required printer-hours across multiple printer profiles by lowest estimated operating cost, including machine usage and electricity, while exposing capacity shortfalls.
- **Machine Hourly Cost Helper:** Estimate printer depreciation and maintenance cost per print hour from the printer purchase price and expected useful print hours.
- **Filament Spool Tracking:** Estimate used filament, remaining grams, and proportional remaining material value.
- **Multi-Material Costing:** Calculate each material/color line independently, including optional waste allowances.
- **STL Mesh Analysis:** Inspect binary and ASCII STL files for triangle count, surface area, volume estimate, and bounding-box dimensions.
- **Mesh Repair and Printability Engine:** Repair a copy of STL meshes, inspect topology, estimate wall thickness, flag overhang/thin-feature risks, test axis-aligned build orientations, and export GLB previews. See [mesh repair documentation](docs/mesh-repair-analysis.md).
- **3MF Package Inspection:** Read core 3MF model metadata, units, objects, mesh counts, build items, material groups, and component references.
- **Mesh Printability Planning:** Deterministic build-orientation search and conservative multi-instance plate packing. See [mesh printability](docs/mesh-printability.md).
- **Advanced Mesh Topology:** BVH-accelerated triangle self-intersection checks, coplanar overlap detection, and bow-tie/non-manifold vertex-link diagnostics, boundary-loop metrics, and planar hole-fill triangulation. See [advanced mesh topology](docs/advanced-mesh-topology.md).
- **3MF Repair QA + CLI:** Reproducible original/repaired QA bundles with hashes, structured warnings, JSON report schema, and `python -m hx3d_print_toolkit` commands for inspect, preview, repair and QA export.
- **External Slicer Validation:** Optional PrusaSlicer/OrcaSlicer-style CLI integration with version detection, timeout enforcement, atomic G-code output, and motion/layer/extrusion/bounds inspection with modal G-code state, per-tool material/retraction analysis, build-volume validation, and reproducible QA bundles. See [slicer validation](docs/slicer-validation.md).
- **Metadata-Safe 3MF Repair:** Remove degenerate and exact duplicate triangles in a separate package copy while preserving vertex/property indices, per-triangle material assignments, components, build transforms, model metadata, and unrelated package parts. See [3MF repair documentation](docs/3mf-repair.md).
- **Break-Even Planning:** Estimate the whole number of items required to cover fixed and variable costs.
- **Profit Projection:** Project revenue, costs, profit/loss, and profit margin for a planned batch.
- **Printer Cost Comparison:** Rank the estimated cost of the same G-code job across multiple printer profiles.
- **G-code Diagnostics:** Flag structural signals such as missing extrusion, missing positive Z, high retraction ratio, and missing slicer-time metadata.
- **Material Cost Comparison:** Rank candidate filament prices for the same required mass, including separate waste allowances.
- **Production Batch Planning:** Estimate plate count, parallel printer cycles, reserve quantity, and working days.
- **JSON and CSV Export:** Serialize toolkit reports and tabular rows without third-party dependencies.
- **Slicer Profile Import:** Read-only parsing of JSON and INI-style Bambu Studio, OrcaSlicer, and PrusaSlicer exports.
- **Printer and Filament Profiles:** Extract common machine dimensions, nozzle/filament diameters, temperatures, and explicitly supplied material density.
- **Profile Comparison:** Detect changed and missing settings between two exported slicer configurations.
- **Global Currencies and Localization:** Search all 178 current ISO 4217 codes (currencies, funds, metals and special codes) by Arabic or English names and code; format reports in Arabic (RTL) or English (LTR), with explicit-rate conversion support.
- **Validation Engine:** Check explicit printer/filament profile conflicts, build-volume limits, temperature ranges, and conservative layer-height heuristics.
- **Cost Diagnostics:** Detect caller-declared duplicate waste/tax/electricity assumptions and verify cost-report arithmetic before relying on a quote.
- **G-code Analysis:** Inspect common FDM G-code for movement distances, extrusion, retractions, per-tool usage, layer counts, Z height, and slicer-provided time metadata.
- **Per-Item Cost:** Split a print job total across the number of identical items produced.
- **Markup Pricing:** Add a percentage-based markup to the calculated cost.
- **Profit-Margin Pricing:** Calculate a selling price from a target gross profit margin instead of a cost markup.
- **Input Validation:** Reject negative, invalid, boolean, NaN, and infinite numeric values.
- **Overflow Protection:** Reject calculations whose intermediate or final results exceed the finite range supported by Python floats.
- **More Accurate Cost Summation:** Use accurate floating-point summation for subtotals and final totals.
- **Automated Tests:** Run unit tests automatically through GitHub Actions on the main branch and feature branches.

## Requirements

- Python 3.10 or newer.
- pip.

## Installation

Clone the repository:

```bash
git clone https://github.com/hx3duae-ai/hx3d-print-toolkit.git
cd hx3d-print-toolkit
```

Install the package:

```bash
python -m pip install -e .
```

## Usage

```python
from hx3d_print_toolkit import (
    calculate_machine_hourly_cost,
    calculate_print_cost,
)

machine_rate = calculate_machine_hourly_cost(
    printer_purchase_cost=2000,
    expected_lifetime_hours=4000,
    residual_value=0,
    maintenance_cost_per_hour=0.25,
)

result = calculate_print_cost(
    filament_grams=100,
    filament_price_per_kg=80,
    print_hours=2,
    printer_power_watts=100,
    electricity_price_per_kwh=0.30,
    labor_minutes=30,
    labor_rate_per_hour=20,
    machine_cost_per_hour=machine_rate,
    other_costs=2,
    markup_percent=10,
    tax_percent=5,
    quantity=2,
)

print(f"Material: {result.material_cost:.2f}")
print(f"Electricity: {result.electricity_cost:.2f}")
print(f"Energy used: {result.energy_kwh:.3f} kWh")
report = result.to_dict()
print(f"Labor: {result.labor_cost:.2f}")
print(f"Machine usage: {result.machine_cost:.2f}")
print(f"Subtotal: {result.subtotal:.2f}")
print(f"Markup: {result.markup_amount:.2f}")
print(f"Print job total before tax: {result.total:.2f}")
print(f"Tax: {result.tax_amount:.2f}")
print(f"Customer total: {result.customer_total:.2f}")
print(f"Cost per item before tax: {result.cost_per_item:.2f}")
```

To use a target gross profit margin instead of a markup, leave `markup_percent` at its default of zero and pass `profit_margin_percent=20` (for example). Do not combine a positive markup with a profit-margin target.

## Filament Waste Allowance

The print cost function accepts filament_waste_percent as an optional extra allowance on top of the slicer-reported filament_grams. For example, a 5% allowance on 100 g adds 5 g to the material-cost calculation.

Use this only for additional waste that is not already included in the slicer estimate. Do not count supports, purge towers, skirts, or brims twice when the slicer has already included them.

## Filament Spool Tracking

Use calculate_filament_spool_usage to estimate how much of a purchased spool has been used and the proportional value of the remaining filament:

~~~python
from hx3d_print_toolkit import calculate_filament_spool_usage

spool = calculate_filament_spool_usage(
    spool_cost=80,
    spool_net_weight_grams=1000,
    filament_used_grams=125,
)

print(f"Used: {spool.filament_used_grams:.0f} g")
print(f"Remaining: {spool.filament_remaining_grams:.0f} g")
print(f"Used value: {spool.used_material_cost:.2f}")
print(f"Remaining value: {spool.remaining_material_value:.2f}")
print(f"Used: {spool.used_percent:.1f}%")
~~~

The spool net weight must be the filament weight only; exclude the empty spool and packaging. The helper rejects a used amount above the spool's declared net weight.

## Multi-Material and Multi-Color Prints

For prints that use more than one filament type or color, use calculate_multi_material_cost. Each entry has its own material name, grams, price per kilogram, and optional waste allowance.

~~~python
from hx3d_print_toolkit import (
    FilamentMaterial,
    calculate_multi_material_cost,
)

materials = calculate_multi_material_cost([
    MaterialPriceProfile(
        name="PLA Black",
        filament_grams=100,
        price_per_kg=80,
    ),
    MaterialPriceProfile(
        name="PLA White",
        filament_grams=50,
        price_per_kg=100,
        waste_percent=10,
    ),
])

print(f"Total filament: {materials.total_filament_grams:.1f} g")
print(f"Total material cost: {materials.total_material_cost:.2f}")
for item in materials.items:
    print(f"{item.name}: {item.total_grams:.1f} g / {item.material_cost:.2f}")
~~~

The multi-material helper returns the material cost separately from electricity, labor, machine usage, and pricing. Its dictionary report can be included in a larger application report. Pass its total into additional_material_cost in calculate_print_cost when you want the main print report to include those materials in the subtotal. Set the regular single-filament grams and price to zero when the multi-material result represents all filament for the job.

## Cost Model

The calculator uses these formulas:

- Adjusted filament grams = slicer-reported grams + optional waste allowance.
- Material cost = adjusted filament grams / 1000 × filament price per kg.
- Spool cost per gram = spool purchase price / spool net filament grams.
- Each multi-material line is priced independently, then line costs and filament weights are summed.
- Remaining spool value = spool cost per gram × remaining filament grams.
- Energy usage = printer watts / 1000 × print hours (in kWh).
- Electricity cost = energy usage × electricity price per kWh.
- Labor cost = labor minutes / 60 × labor hourly rate.
- Machine depreciation per hour = (printer purchase cost - residual value) / expected lifetime print hours.
- Machine hourly rate = machine depreciation per hour + maintenance cost per hour.
- Machine usage cost = print hours × machine hourly rate.
- Total material cost = direct material cost + additional pre-calculated material cost.
- Subtotal = total material cost + electricity + labor + machine usage + other costs.
- Markup amount = subtotal × markup percentage / 100.
- Markup selling price = subtotal + markup amount.
- Target-margin selling price = subtotal / (1 - target profit margin / 100).
- Profit margin amount = target-margin selling price - subtotal.
- Tax amount = pre-tax selling price × tax percentage / 100.
- Customer total = pre-tax selling price + tax amount.
- Cost per item = pre-tax print job total / quantity.

The `calculate_machine_hourly_cost` helper estimates depreciation and maintenance per actual print hour. `expected_lifetime_hours` should represent estimated usable printing hours, not calendar hours. The residual value cannot exceed the purchase cost, and expected lifetime hours must be greater than zero.

The `machine_cost_per_hour` input is intended for user-estimated machine depreciation, maintenance, and wear. Do not include electricity in this rate because electricity is calculated separately.

The `quantity` input is the number of identical items produced by one print job. Material, print time, labor, and other costs should describe the complete print job, not a single item. The per-item result is the print job total divided by this quantity.

All monetary inputs must use the same currency.

`markup_percent` is a cost-plus markup: a 20% markup on a cost of 100 produces a price of 120. `profit_margin_percent` targets gross profit as a percentage of the selling price: a 20% margin on a cost of 100 produces a price of 125 and a profit amount of 25. The two methods are alternatives, not interchangeable values.

`profit_margin_amount` is zero when using markup. `markup_amount` is zero when using a target profit margin. The target margin is a gross margin on the costs entered into this calculator; it does not include taxes, shipping, payment fees, marketplace fees, or any other costs that were not entered.

The filament spool helper assumes the consumed filament is valued proportionally at the spool purchase price. It does not estimate the empty spool weight or infer remaining material from a photo or sensor.

The CostBreakdown result exposes energy_kwh, tax_amount, customer_total, total_material_cost, and a to_dict() method for applications that need a JSON-friendly cost report. The optional tax percentage is supplied by the caller; this library does not select tax rates or determine tax treatment. The profit-margin calculation is performed before tax, and tax is added after the selling price is calculated.

The calculator uses Python floating-point arithmetic and does not automatically round results to a currency minor unit. Round values when formatting them for display or when applying your own pricing rules.

## Running Tests

Run the test suite from the project root:

```bash
python -m unittest discover -s tests -v
```

GitHub Actions also runs automated tests when changes are pushed to the main branch or a feature/** branch, and when pull requests target the main branch.

## STL Mesh Analysis

Analyze an STL file directly from disk:

~~~python
from hx3d_print_toolkit import analyze_stl_file

mesh = analyze_stl_file("sample.stl")
print(f"Format: {mesh.format}")
print(f"Triangles: {mesh.triangle_count}")
print(f"Surface area: {mesh.surface_area:.2f}")
print(f"Volume: {mesh.volume:.2f}")
print(f"Bounding box: {mesh.bounding_box_size}")
print(mesh.to_dict())
~~~

The analyzer supports binary and ASCII STL. It reports geometry in the units used by the file; STL does not encode a unit, although millimeters are common in 3D printing. The volume estimate is meaningful for closed meshes with consistently oriented faces. The analyzer does not repair meshes, verify manifold topology, or guarantee that an open mesh has a physically meaningful volume.

## Multi-Tool G-code Material Costing

The helper converts each tool's positive extrusion length to estimated grams using that tool's own filament diameter and density, then calculates per-material waste and price:

~~~python
from hx3d_print_toolkit import (
    GCodeToolMaterial,
    calculate_multi_material_print_cost_from_gcode,
)

report = calculate_multi_material_print_cost_from_gcode(
    open('multi_color.gcode', encoding='utf-8').read(),
    tool_materials={
        0: GCodeToolMaterial('PLA Black', 80, 1.24, 1.75, 5),
        1: GCodeToolMaterial('PETG White', 100, 1.27, 1.75, 0),
    },
    printer_power_watts=100,
    electricity_price_per_kwh=0.30,
    markup_percent=15,
    tax_percent=5,
)

print(report.materials.to_dict())
print(report.cost.to_dict())
~~~

Every tool that extrudes filament needs a matching GCodeToolMaterial entry. Material density must match the actual filament. This feature assumes conventional filament-length E values; it does not interpret volumetric extrusion modes or slicer-specific tool macros.

## G-code to Print-Cost Integration

Use calculate_print_cost_from_gcode to pass the G-code-derived filament mass and slicer time into the main pricing engine:

~~~python
from hx3d_print_toolkit import calculate_print_cost_from_gcode

report = calculate_print_cost_from_gcode(
    open("sample.gcode", encoding="utf-8").read(),
    filament_price_per_kg=80,
    printer_power_watts=100,
    electricity_price_per_kwh=0.30,
    filament_density_g_cm3=1.24,  # supply the density for your actual filament
    markup_percent=15,
    tax_percent=5,
)

print(report.cost.to_dict())
print(report.analysis.to_dict())
~~~

The helper uses slicer-reported time when available. If the file has no recognized time comment, pass print_hours explicitly. Filament density is required because PLA, PETG, ABS, and filled filaments do not share one universal density. The result remains an estimate; validate it against the slicer material totals and the actual filament specification.

## G-code Analysis

Inspect a sliced G-code file and estimate filament volume from the configured filament diameter:

~~~python
from hx3d_print_toolkit import analyze_gcode_file

job = analyze_gcode_file(
    "sample.gcode",
    filament_diameter_mm=1.75,
    filament_density_g_cm3=1.24,
)

print(f"Extruded filament: {job.total_extrusion_length_mm:.1f} mm")
print(f"Retractions: {job.total_retraction_length_mm:.1f} mm")
print(f"Estimated filament mass: {job.filament_mass_grams:.2f} g")
print(f"Layers: {job.layer_count}")
print(f"Maximum Z: {job.max_z_height_mm:.2f} mm")
print(f"Slicer time: {job.estimated_time_seconds} seconds")
print(job.to_dict())
~~~

The analyzer supports common linear G0/G1 movement, absolute/relative XYZ and E modes, G92 extruder resets, millimeter/inch units, tool selection, and common slicer time/layer comments. Filament mass is an estimate based on the supplied filament diameter and density. G-code is firmware- and slicer-specific: this parser does not execute macros, simulate acceleration or pressure advance, interpret volumetric extrusion, apply tool offsets, or estimate time when the slicer does not provide recognized time metadata. Arc moves (G2/G3) are not included in linear distance totals.

## Break-Even and Batch Profit Planning

Estimate how many items need to sell to cover fixed costs, or project the result of a planned batch:

```python
from hx3d_print_toolkit import calculate_break_even, project_profit

break_even = calculate_break_even(
    fixed_costs=500,
    selling_price_per_item=35,
    variable_cost_per_item=20,
)
print(break_even.to_dict())

forecast = project_profit(
    quantity=40,
    selling_price_per_item=35,
    variable_cost_per_item=20,
    fixed_costs=500,
)
print(forecast.to_dict())
```

Use one currency consistently. Variable cost should include costs that change with each item; fixed costs should cover the period or batch being planned. These helpers do not determine tax, shipping, payment fees, or marketplace fees unless you include them in the supplied cost assumptions.

## Compare the Same G-code Across Printers

Compare one sliced job using different printer power, electricity tariffs, filament prices and densities, machine-hour costs, labor, waste, and pricing assumptions:

```python
from hx3d_print_toolkit import PrinterCostProfile, compare_gcode_costs

comparison = compare_gcode_costs(
    open("sample.gcode", encoding="utf-8").read(),
    printers=[
        PrinterCostProfile(
            name="Printer A",
            printer_power_watts=100,
            electricity_price_per_kwh=0.30,
            filament_price_per_kg=80,
            filament_density_g_cm3=1.24,
            machine_cost_per_hour=0.50,
        ),
        PrinterCostProfile(
            name="Printer B",
            printer_power_watts=250,
            electricity_price_per_kwh=0.30,
            filament_price_per_kg=80,
            filament_density_g_cm3=1.24,
            machine_cost_per_hour=0.25,
        ),
    ],
)

for item in comparison.items:
    print(item.rank, item.printer_name, item.report.cost.customer_total)
print(comparison.to_dict())
```

The comparison ranks profiles by estimated customer total, including configured markup and tax. Each profile can override slicer time with its own `print_hours`. This is a cost-only comparison: it does not retime G-code for different printers or verify firmware, build-volume, nozzle, material, or motion-system compatibility. Use a printer-specific slice/time estimate when comparing actual production workflows.

## 3MF Package Inspection

Inspect a 3MF package without extracting its contents:

~~~python
from hx3d_print_toolkit import analyze_3mf_file

project = analyze_3mf_file("sample.3mf")
print(f"Model unit: {project.unit}")
print(f"Objects: {project.object_count}")
print(f"Mesh triangles: {project.triangle_count}")
print(f"Build items: {project.build_item_count}")
print(f"Material entries: {project.base_material_count}")
print(project.to_dict())
~~~

The inspector reads the package relationship to locate its model part and reports core-model structure, metadata, resource counts, and references. It does not render the project, apply component or build transforms, resolve extension-defined geometry, calculate world-space assembly dimensions, or validate printer-specific settings. Required extension identifiers are included in the report so applications can decide whether they support the file's full meaning.

## G-code Diagnostics

Run conservative checks over a G-code file and inspect findings:

```python
from hx3d_print_toolkit import analyze_gcode_quality

report = analyze_gcode_quality(
    open("sample.gcode", encoding="utf-8").read(),
    max_retraction_to_extrusion_ratio=0.5,
)
print(report.status, report.warning_count)
for finding in report.findings:
    print(finding.code, finding.severity, finding.message)
```

Diagnostics are rule-based hints, not print-failure predictions. A warning should prompt review; an `ok` status does not certify G-code safety or printer compatibility.

## Compare Filament Material Costs

Compare the material-only cost of the same required mass:

```python
from hx3d_print_toolkit import MaterialPriceProfile, compare_material_costs

result = compare_material_costs(
    125,
    [
        MaterialPriceProfile("PLA Basic", 65, 0),
        MaterialPriceProfile("PLA Premium", 110, 0),
        MaterialPriceProfile("PETG", 80, 5),
    ],
)
for option in result.options:
    print(option.rank, option.name, option.estimated_cost)
```

This compares price assumptions only. It does not determine whether materials are interchangeable or suitable for a particular printer, product, strength requirement, or application.

## Production Batch Planning

Estimate the number of plates and parallel print cycles for an order:

```python
from hx3d_print_toolkit import plan_production_batch

plan = plan_production_batch(
    requested_items=50,
    items_per_plate=4,
    print_hours_per_plate=3.5,
    printers_available=3,
    setup_hours_per_cycle=0.25,
    failure_reserve_percent=5,
    working_hours_per_day=16,
)
print(plan.to_dict())
```

The planner assumes identical plate durations and parallel availability of the listed printers. It is a capacity estimate, not a shift-aware scheduler, and does not account for maintenance, staggered starts, operator availability, or printer-specific speeds.

## Export JSON and CSV Reports

```python
from hx3d_print_toolkit import export_report_json, export_rows_csv

json_text = export_report_json(plan)
csv_text = export_rows_csv([
    {"material": "PLA", "grams": 125, "cost": 8.13},
    {"material": "PETG", "grams": 80, "cost": 6.40},
])
```

JSON export accepts dataclass reports, toolkit reports with `to_dict()`, and JSON-compatible values. CSV export accepts iterable mapping rows; nested dataclasses, mappings, and sequences are encoded as JSON text in their cells. See [the packaging and report export guide](docs/package-quality-and-exports.md) for serialization rules and wheel build checks.

## Advanced 3MF Geometry

The advanced 3MF inspector applies core build and component transforms, normalizes dimensions to millimetres, reports mesh topology and quality diagnostics, compares geometry reports, and checks axis-aligned fit against a supplied printer volume. See [the 50-capability 3MF geometry guide](docs/advanced-3mf-geometry.md) for supported behavior and limitations.

## Type Checking Support

The installed package includes a `py.typed` marker so compatible type checkers can consume its inline annotations. CI builds and installs the wheel before testing, rather than relying only on an editable source install.

## Import and Compare Slicer Profiles

Parse exported JSON or INI-style settings without changing the source file:

```python
from hx3d_print_toolkit import (
    parse_slicer_config, extract_printer_profile,
    extract_filament_profile, compare_slicer_configs,
)

printer_config = parse_slicer_config(open('printer_profile.ini', encoding='utf-8').read())
printer = extract_printer_profile(printer_config)
print(printer.to_dict())

filament_config = parse_slicer_config(open('filament_profile.json', encoding='utf-8').read())
filament = extract_filament_profile(filament_config)
print(filament.to_dict())

other = parse_slicer_config(open('another_printer.ini', encoding='utf-8').read())
differences = compare_slicer_configs(printer_config, other)
print(differences.to_dict())
```

The parser accepts generic JSON and INI-style exports and can label inputs as bambu, orca, or prusa. It does not claim complete support for every slicer version, vendor extension, preset inheritance rule, or project archive. Unknown values remain available as raw settings; duplicate and unparsed INI lines are reported. Profile extraction is deliberately conservative: missing density or dimensions remain None, never guessed. Comparison reports raw setting differences, not whether two values are semantically compatible. Import is read-only and never applies settings to a printer.
## Currencies and Arabic/English

See [the currency and localization guide](docs/currencies-and-localization.md) for the currency catalog, bilingual search, localized report formatting, and explicit-rate conversion. Selecting a currency does not silently reinterpret existing inputs; conversion rates must be supplied by the caller.

## Validation and Conflict Checks

See [the validation guide](docs/validation.md) for profile-based print-setting checks, cost double-counting diagnostics, report integrity validation, severity levels, and Python examples. Checks use supplied data only; missing specifications are never guessed.

## External Slicer Validation and QA

The optional slicer integration, profile compatibility checks, G-code safety
analysis, and QA-bundle verification are documented in the
[100-task slicer QA roadmap](docs/slicer-validation-roadmap-100.md),
[advanced adapter guide](docs/slicer-advanced.md), and
[G-code safety guide](docs/slicer-quality.md). External slicer binaries are
never downloaded automatically; real-binary tests are opt-in.

## Costing and Production Intelligence Roadmap

The [110-task costing and production intelligence roadmap](docs/costing-production-intelligence-110.md) tracks planned extensions and verification work. Checklist entries are not claims of implementation; each task requires code, tests, documentation, and relevant CI evidence.

## Project Roadmap

Planned improvements include:

- Extended 3MF transform, assembly, and extension-aware geometry analysis.
- Full slicer project archives, preset inheritance, and deeper vendor-specific profile semantics.
- Additional G-code dialect coverage and optional motion-time estimation with clearly documented assumptions.
- More automated tests and documentation.

Features listed in the roadmap are planned and may not be available yet.

## Contributing

Contributions are welcome!

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Add or update tests.
5. Submit a pull request.

Please keep contributions focused, documented, and tested.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

---

**HX 3D Print Toolkit**  
Open-source tools for the 3D printing community.
