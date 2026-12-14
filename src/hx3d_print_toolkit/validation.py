"""Conservative, read-only diagnostics for print settings and costing."""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Any, Mapping
from .profiles import FilamentProfile, PrinterProfile, SlicerConfig

@dataclass(frozen=True)
class ValidationFinding:
    code: str
    severity: str
    field: str
    actual: Any
    expected: Any
    source: str
    message: str
    recommendation: str
    blocks_calculation: bool = False
    def to_dict(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in self.__dataclass_fields__}

@dataclass(frozen=True)
class ValidationReport:
    findings: tuple[ValidationFinding, ...] = ()
    @property
    def critical_count(self): return sum(x.severity == "critical" for x in self.findings)
    @property
    def warning_count(self): return sum(x.severity == "warning" for x in self.findings)
    @property
    def info_count(self): return sum(x.severity == "info" for x in self.findings)
    @property
    def blocks_calculation(self): return any(x.blocks_calculation for x in self.findings)
    @property
    def status(self):
        return "blocked" if self.blocks_calculation else "warning" if self.warning_count else "passed"
    def to_dict(self):
        return {"status": self.status, "blocks_calculation": self.blocks_calculation,
                "critical_count": self.critical_count, "warning_count": self.warning_count,
                "info_count": self.info_count, "finding_count": len(self.findings),
                "findings": [x.to_dict() for x in self.findings]}

def _f(code, severity, field, actual, expected, source, message, recommendation, blocks=False):
    return ValidationFinding(code, severity, field, actual, expected, source,
                             message, recommendation, blocks)

def _positive(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)): return False
    try: return math.isfinite(float(value)) and value > 0
    except (ValueError, OverflowError): return False

def _config_num(config, *keys):
    if config is None: return None
    for key in keys:
        raw = config.get(key)
        if raw is not None:
            try:
                n = float(raw.strip().split(",")[0])
                if math.isfinite(n): return n
            except (ValueError, AttributeError, OverflowError): pass
    return None

def validate_print_configuration(*, printer: PrinterProfile | None = None,
        filament: FilamentProfile | None = None, config: SlicerConfig | None = None,
        layer_height_mm: float | None = None, nozzle_temperature_c: float | None = None,
        bed_temperature_c: float | None = None,
        build_volume_mm: tuple[float, float, float] | None = None,
        allow_builtin_heuristics: bool = True) -> ValidationReport:
    """Compare only caller-supplied profiles/settings; unknown values stay unknown."""
    if printer is not None and not isinstance(printer, PrinterProfile):
        raise ValueError("printer must be a PrinterProfile or None.")
    if filament is not None and not isinstance(filament, FilamentProfile):
        raise ValueError("filament must be a FilamentProfile or None.")
    if config is not None and not isinstance(config, SlicerConfig):
        raise ValueError("config must be a SlicerConfig or None.")
    layer_height_mm = layer_height_mm if layer_height_mm is not None else _config_num(config, "layer_height")
    nozzle_temperature_c = nozzle_temperature_c if nozzle_temperature_c is not None else _config_num(config, "nozzle_temperature", "nozzle_temperature_initial_layer")
    bed_temperature_c = bed_temperature_c if bed_temperature_c is not None else _config_num(config, "bed_temperature", "hot_plate_temp")
    out = []
    if printer and filament and printer.filament_diameter_mm is not None and filament.diameter_mm is not None:
        if not math.isclose(printer.filament_diameter_mm, filament.diameter_mm, rel_tol=1e-9, abs_tol=1e-9):
            out.append(_f("FILAMENT_DIAMETER_MISMATCH","critical","filament_diameter_mm",
                filament.diameter_mm,printer.filament_diameter_mm,"user_profiles",
                "Printer and filament profiles specify different filament diameters.",
                "Select matching profiles or correct the exported values.",True))
    if layer_height_mm is not None:
        if not _positive(layer_height_mm):
            out.append(_f("INVALID_LAYER_HEIGHT","critical","layer_height_mm",layer_height_mm,
                "finite value > 0","input","Layer height must be a finite positive number.",
                "Correct the layer-height value before proceeding.",True))
        elif allow_builtin_heuristics and printer and printer.nozzle_diameter_mm and layer_height_mm > printer.nozzle_diameter_mm:
            out.append(_f("LAYER_HEIGHT_EXCEEDS_NOZZLE","warning","layer_height_mm",
                layer_height_mm,f"<= {printer.nozzle_diameter_mm}","HX3D built-in heuristic",
                "Layer height exceeds the supplied nozzle diameter.",
                "Review this combination; the check is a heuristic, not a universal slicer limit."))
    if filament and filament.nozzle_temperature_c and nozzle_temperature_c is not None:
        low, high = min(filament.nozzle_temperature_c), max(filament.nozzle_temperature_c)
        if not low <= nozzle_temperature_c <= high:
            out.append(_f("NOZZLE_TEMPERATURE_OUTSIDE_PROFILE","critical","nozzle_temperature_c",
                nozzle_temperature_c,{"minimum":low,"maximum":high},"user_filament_profile",
                "Nozzle temperature is outside the supplied filament profile range.",
                "Verify the manufacturer's specification and selected filament profile.",True))
    if filament and filament.bed_temperature_c and bed_temperature_c is not None:
        low, high = min(filament.bed_temperature_c), max(filament.bed_temperature_c)
        if not low <= bed_temperature_c <= high:
            out.append(_f("BED_TEMPERATURE_OUTSIDE_PROFILE","warning","bed_temperature_c",
                bed_temperature_c,{"minimum":low,"maximum":high},"user_filament_profile",
                "Bed temperature is outside the supplied filament profile range.",
                "Review the material profile and build-surface requirements."))
    if build_volume_mm is not None:
        if not isinstance(build_volume_mm,(tuple,list)) or len(build_volume_mm)!=3 or not all(_positive(x) for x in build_volume_mm):
            out.append(_f("INVALID_BUILD_VOLUME","critical","build_volume_mm",build_volume_mm,
                "three finite positive dimensions in mm","input","Build volume must contain positive X, Y and Z dimensions.",
                "Supply the model dimensions in millimetres.",True))
        elif printer:
            dims = (*printer.bed_size_mm[:2], printer.max_print_height_mm) if printer.bed_size_mm and len(printer.bed_size_mm)>=2 and printer.max_print_height_mm else None
            if dims:
                for axis, actual, maximum in zip("xyz",build_volume_mm,dims):
                    if actual > maximum:
                        out.append(_f("BUILD_VOLUME_EXCEEDS_PRINTER_"+axis.upper(),"critical",
                            "build_volume_"+axis+"_mm",actual,maximum,"user_printer_profile",
                            f"Model size exceeds the supplied printer {axis.upper()} limit.",
                            "Reorient or split the model, choose another printer, or verify the profile.",True))
    return ValidationReport(tuple(out))

def validate_cost_assumptions(inputs: Mapping[str, Any]) -> ValidationReport:
    """Flag double-counting only when the caller explicitly declares the overlap."""
    if not isinstance(inputs, Mapping): raise ValueError("inputs must be a mapping.")
    out=[]
    if _positive(inputs.get("filament_waste_percent",0)) and inputs.get("slicer_includes_waste") is True:
        out.append(_f("DUPLICATE_FILAMENT_WASTE","critical","filament_waste_percent",
            inputs["filament_waste_percent"],0,"caller_declared_assumptions",
            "Additional waste is enabled although the slicer estimate already includes waste.",
            "Set additional waste to zero or provide a baseline that excludes it.",True))
    if _positive(inputs.get("tax_percent",0)) and inputs.get("tax_already_included") is True:
        out.append(_f("DUPLICATE_TAX","critical","tax_percent",inputs["tax_percent"],0,
            "caller_declared_assumptions","Tax is added to a base already declared tax-inclusive.",
            "Use a tax-exclusive base or disable the extra tax calculation.",True))
    if _positive(inputs.get("markup_percent",0)) and _positive(inputs.get("profit_margin_percent",0)):
        out.append(_f("MARKUP_AND_MARGIN_BOTH_SET","critical","pricing_method",
            {"markup_percent":inputs["markup_percent"],"profit_margin_percent":inputs["profit_margin_percent"]},
            "one pricing method","calculator_contract","Markup and target gross margin are mutually exclusive.",
            "Choose markup_percent or profit_margin_percent, not both.",True))
    if inputs.get("electricity_in_machine_rate") is True and _positive(inputs.get("printer_power_watts",0)):
        out.append(_f("POSSIBLE_DUPLICATE_ELECTRICITY","warning","machine_cost_per_hour",
            "electricity included","machine rate excludes electricity","caller_declared_assumptions",
            "Electricity is declared in the machine rate and separately calculated from power.",
            "Remove electricity from the machine rate or disable separate electricity costing."))
    return ValidationReport(tuple(out))

def validate_cost_breakdown(report: Any) -> ValidationReport:
    """Check arithmetic identities in a CostBreakdown-compatible report."""
    fields=("material_cost","additional_material_cost","electricity_cost","labor_cost",
        "machine_cost","other_costs","subtotal","markup_amount","profit_margin_amount",
        "total","tax_amount","customer_total","filament_base_grams","filament_waste_grams",
        "total_filament_grams","quantity","cost_per_item","total_material_cost")
    if any(not hasattr(report,x) for x in fields):
        raise ValueError("report must be a CostBreakdown-compatible object.")
    out=[]
    def check(code,field,actual,expected,fix):
        try: valid=not isinstance(actual,bool) and math.isfinite(float(actual)) and math.isclose(float(actual),expected,rel_tol=1e-9,abs_tol=1e-9)
        except (TypeError,ValueError,OverflowError): valid=False
        if not valid:
            out.append(_f(code,"critical",field,actual,expected,"cost_report_invariant",
                f"{field} does not reconcile with the report components.",fix,True))
    try:
        mat=math.fsum((report.material_cost,report.additional_material_cost))
        sub=math.fsum((report.material_cost,report.additional_material_cost,report.electricity_cost,
            report.labor_cost,report.machine_cost,report.other_costs))
        price=math.fsum((report.subtotal,report.markup_amount,report.profit_margin_amount))
        customer=math.fsum((report.total,report.tax_amount))
        grams=math.fsum((report.filament_base_grams,report.filament_waste_grams))
        unit=report.total/report.quantity
    except (OverflowError,TypeError,ValueError,ZeroDivisionError):
        return ValidationReport((_f("COST_REPORT_ARITHMETIC_INVALID","critical","report",None,
            "finite consistent arithmetic","cost_report_invariant",
            "Cost report cannot be reconciled safely.","Recalculate from validated inputs.",True),))
    check("MATERIAL_TOTAL_MISMATCH","total_material_cost",report.total_material_cost,mat,"Recheck material lines.")
    check("SUBTOTAL_MISMATCH","subtotal",report.subtotal,sub,"Recalculate all cost components.")
    check("SELLING_PRICE_MISMATCH","total",report.total,price,"Check markup or gross-margin amount.")
    check("CUSTOMER_TOTAL_MISMATCH","customer_total",report.customer_total,customer,"Add tax once after the pre-tax price.")
    check("FILAMENT_TOTAL_MISMATCH","total_filament_grams",report.total_filament_grams,grams,"Recheck baseline grams and waste.")
    check("UNIT_COST_MISMATCH","cost_per_item",report.cost_per_item,unit,"Recheck quantity and job total.")
    return ValidationReport(tuple(out))
