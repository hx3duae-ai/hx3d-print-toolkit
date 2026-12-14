"""HX 3D Print Toolkit.

Open-source utilities for 3D printing developers.
"""

from .batch import BatchPlan, plan_production_batch
from .maintenance import MaintenanceInterval, MaintenanceDueItem, MaintenancePlan, plan_preventive_maintenance
from .downtime import DowntimeImpact, calculate_downtime_impact
from .yield_analysis import ProductionYieldReport, analyze_production_yield
from .defect_analysis import DefectObservation, DefectParetoItem, DefectParetoReport, analyze_defect_pareto
from .finishing import FinishingStep, FinishingStepResult, FinishingCostReport, calculate_finishing_cost
from .packaging import PackagingComponent, PackagingCostLine, PackagingCostReport, calculate_packaging_cost
from .shift_capacity import ShiftCapacityReport, assess_shift_capacity
from .queue import PrintQueueJob, ScheduledPrintJob, PrintQueueSchedule, schedule_print_queue
from .printer_tco import PrinterOwnershipProfile, PrinterOwnershipResult, PrinterOwnershipComparison, compare_printer_ownership_costs
from .make_or_buy import MakeBuyComparison, compare_make_or_buy
from .printer_economics import (
    PrinterProfitabilityProfile, PrinterProfitabilityJob,
    PrinterProfitabilityResult, PrinterProfitabilityComparison,
    compare_printer_profitability,
)
from .suppliers import (
    SupplierBulkTier, MaterialSupplierOffer, SupplierOfferResult,
    SupplierOfferComparison, compare_material_supplier_offers,
)
from .replenishment import (
    MaterialReplenishmentRequest, MaterialReplenishmentItem,
    FilamentReplenishmentPlan, plan_filament_replenishment,
)
from .material_usage import (
    MaterialUsageGroup, MaterialUsageSummary, summarize_order_materials_by_material,
)
from .printer_utilization import (
    PrinterUtilizationInput, PrinterUtilizationResult,
    PrinterFleetUtilization, analyze_printer_utilization,
)
from .quotations import CustomerQuote, create_customer_quote
from .discount_tiers import QuantityDiscountTier, QuantityDiscount, calculate_quantity_discount
from .actuals import MetricVariance, ProductionVarianceReport, compare_production_actuals
from .order_materials import OrderMaterialLine, OrderMaterialAnalysis, analyze_order_materials
from .capacity import ProductionCapacityReport, assess_production_capacity
from .estimates import EstimateDifference, PrintEstimateComparison, compare_print_estimates
from .job_validation import PrintJobValidationReport, validate_print_job
from .order import (PrintOrderItem, PrintOrderLineResult, PrintOrderReport, SampleAmortization, amortize_sample_cost, calculate_print_order, format_print_order_report)
from .scenarios import (PricingScenario, PricingScenarioComparison, compare_pricing_scenarios)
from .printer_farm import (PrinterFarmAllocation, PrinterFarmPlan, PrinterFarmProfile, allocate_print_hours)
from .quality import GCodeFinding, GCodeQualityReport, analyze_gcode_quality
from .currencies import (Currency, CURRENCIES, convert_currency_amount, format_cost_report, format_currency_amount, get_calculator_labels, get_currency, normalize_language, search_currencies)
from .validation import (ValidationFinding, ValidationReport, validate_cost_assumptions, validate_cost_breakdown, validate_print_configuration)
from .material_comparison import (
    MaterialComparison,
    MaterialOption,
    MaterialPriceProfile,
    compare_material_costs,
)
from .reporting import export_report_json, export_rows_csv
from .profiles import (
    ConfigComparison, ConfigDifference, ConfigFinding, FilamentProfile,
    PrinterProfile, SlicerConfig, compare_slicer_configs,
    extract_filament_profile, extract_printer_profile, parse_slicer_config,
)
from .cost import (
    CostBreakdown,
    calculate_machine_hourly_cost,
    calculate_print_cost,
)
from .filament import (
    FilamentSpoolBreakdown,
    calculate_filament_spool_usage,
)
from .materials import (
    FilamentMaterial,
    MaterialCostLine,
    MultiMaterialCostBreakdown,
    calculate_multi_material_cost,
)
from .stl import STLAnalysis, analyze_stl, analyze_stl_file
from .gcode import (
    GCodeAnalysis,
    GCodeCostReport,
    GCodeMultiMaterialCostReport,
    GCodeToolMaterial,
    GCodeToolUsage,
    analyze_gcode,
    analyze_gcode_file,
    calculate_print_cost_from_gcode,
    calculate_multi_material_print_cost_from_gcode,
)
from .business import BreakEvenReport, ProfitProjection, calculate_break_even, project_profit
from .comparison import (
    PrinterCostComparison,
    PrinterCostComparisonItem,
    PrinterCostProfile,
    compare_gcode_costs,
)
from .threemf import (
    ThreeMFAnalysis,
    ThreeMFObjectSummary,
    analyze_3mf,
    analyze_3mf_file,
)

__all__ = [
    "CostBreakdown", "BatchPlan", "plan_production_batch",
    "MaintenanceInterval", "MaintenanceDueItem", "MaintenancePlan", "plan_preventive_maintenance",
    "DowntimeImpact", "calculate_downtime_impact",
    "ProductionYieldReport", "analyze_production_yield",
    "DefectObservation", "DefectParetoItem", "DefectParetoReport", "analyze_defect_pareto",
    "FinishingStep", "FinishingStepResult", "FinishingCostReport", "calculate_finishing_cost",
    "PackagingComponent", "PackagingCostLine", "PackagingCostReport", "calculate_packaging_cost",
    "ShiftCapacityReport", "assess_shift_capacity",
    "PrintQueueJob", "ScheduledPrintJob", "PrintQueueSchedule", "schedule_print_queue",
    "PrinterOwnershipProfile", "PrinterOwnershipResult", "PrinterOwnershipComparison", "compare_printer_ownership_costs",
    "MakeBuyComparison", "compare_make_or_buy",
    "PrinterProfitabilityProfile", "PrinterProfitabilityJob", "PrinterProfitabilityResult",
    "PrinterProfitabilityComparison", "compare_printer_profitability",
    "SupplierBulkTier", "MaterialSupplierOffer", "SupplierOfferResult",
    "SupplierOfferComparison", "compare_material_supplier_offers",
    "MaterialReplenishmentRequest", "MaterialReplenishmentItem",
    "FilamentReplenishmentPlan", "plan_filament_replenishment",
    "MaterialUsageGroup", "MaterialUsageSummary", "summarize_order_materials_by_material",
    "PrinterUtilizationInput", "PrinterUtilizationResult",
    "PrinterFleetUtilization", "analyze_printer_utilization",
    "CustomerQuote", "create_customer_quote",
    "QuantityDiscountTier", "QuantityDiscount", "calculate_quantity_discount",
    "MetricVariance", "ProductionVarianceReport", "compare_production_actuals",
    "OrderMaterialLine", "OrderMaterialAnalysis", "analyze_order_materials",
    "ProductionCapacityReport", "assess_production_capacity",
    "EstimateDifference", "PrintEstimateComparison", "compare_print_estimates",
    "PrintJobValidationReport", "validate_print_job",
    "PrintOrderItem", "PrintOrderLineResult", "PrintOrderReport",
    "SampleAmortization", "amortize_sample_cost", "calculate_print_order", "format_print_order_report",
    "PricingScenario", "PricingScenarioComparison", "compare_pricing_scenarios",
    "PrinterFarmAllocation", "PrinterFarmPlan", "PrinterFarmProfile", "allocate_print_hours",
    "GCodeFinding", "GCodeQualityReport", "analyze_gcode_quality",
    "Currency", "CURRENCIES", "convert_currency_amount", "format_cost_report",
    "format_currency_amount", "get_calculator_labels", "get_currency",
    "normalize_language", "search_currencies",
    "MaterialComparison", "MaterialPriceProfile", "MaterialOption",
    "compare_material_costs", "export_report_json", "export_rows_csv",
    "ConfigComparison", "ConfigDifference", "ConfigFinding", "FilamentProfile",
    "PrinterProfile", "SlicerConfig", "compare_slicer_configs",
    "extract_filament_profile", "extract_printer_profile", "parse_slicer_config",
    "BreakEvenReport", "ProfitProjection", "calculate_break_even", "project_profit",
    "PrinterCostComparison", "PrinterCostComparisonItem", "PrinterCostProfile",
    "compare_gcode_costs", "FilamentSpoolBreakdown", "FilamentMaterial",
    "MaterialCostLine", "MultiMaterialCostBreakdown", "STLAnalysis",
    "analyze_stl", "analyze_stl_file", "GCodeAnalysis", "GCodeCostReport",
    "GCodeMultiMaterialCostReport", "GCodeToolMaterial",
    "calculate_multi_material_print_cost_from_gcode",
    "calculate_print_cost_from_gcode", "GCodeToolUsage", "analyze_gcode",
    "analyze_gcode_file", "ThreeMFAnalysis", "ThreeMFObjectSummary",
    "analyze_3mf", "analyze_3mf_file", "calculate_filament_spool_usage",
    "calculate_multi_material_cost", "calculate_machine_hourly_cost",
    "calculate_print_cost",
]
