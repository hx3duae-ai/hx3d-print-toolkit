import unittest
from hx3d_print_toolkit import (FilamentProfile, PrinterProfile, SlicerConfig,
    calculate_print_cost, validate_cost_assumptions, validate_cost_breakdown,
    validate_print_configuration)

class TestValidationEngine(unittest.TestCase):
    def setUp(self):
        self.printer=PrinterProfile("P","M",0.4,1.75,(220.0,220.0),250.0,"user")
        self.filament=FilamentProfile("PLA","PLA",1.75,(190.0,220.0),(45.0,65.0),1.24,"user")
    def test_matching_profiles_pass(self):
        r=validate_print_configuration(printer=self.printer,filament=self.filament,
            layer_height_mm=.2,nozzle_temperature_c=205,bed_temperature_c=60,build_volume_mm=(100,100,100))
        self.assertEqual(r.status,"passed")
    def test_nozzle_temperature_outside_profile_blocks(self):
        r=validate_print_configuration(filament=self.filament,nozzle_temperature_c=230)
        self.assertTrue(r.blocks_calculation)
        self.assertEqual(r.findings[0].code,"NOZZLE_TEMPERATURE_OUTSIDE_PROFILE")
    def test_bed_temperature_outside_profile_warns(self):
        r=validate_print_configuration(filament=self.filament,bed_temperature_c=80)
        self.assertEqual(r.status,"warning")
        self.assertFalse(r.blocks_calculation)
    def test_build_volume_excess_blocks(self):
        r=validate_print_configuration(printer=self.printer,build_volume_mm=(230,100,100))
        self.assertIn("BUILD_VOLUME_EXCEEDS_PRINTER_X",[x.code for x in r.findings])
    def test_layer_height_heuristic_does_not_block(self):
        r=validate_print_configuration(printer=self.printer,layer_height_mm=.5)
        self.assertEqual(r.status,"warning")
        self.assertFalse(r.blocks_calculation)
    def test_invalid_layer_height_blocks(self):
        self.assertTrue(validate_print_configuration(layer_height_mm=0).blocks_calculation)
    def test_missing_profile_values_are_not_guessed(self):
        sparse=FilamentProfile("unknown",None,None,None,None,None,"user")
        self.assertEqual(validate_print_configuration(filament=sparse,nozzle_temperature_c=260).status,"passed")
    def test_config_values_are_used(self):
        config=SlicerConfig("ini",(("layer_height","0.6"),),(),())
        self.assertEqual(validate_print_configuration(printer=self.printer,config=config).status,"warning")
    def test_invalid_profile_type_rejected(self):
        with self.assertRaises(ValueError): validate_print_configuration(printer=object())
    def test_duplicate_waste_blocks(self):
        r=validate_cost_assumptions({"filament_waste_percent":5,"slicer_includes_waste":True})
        self.assertEqual(r.findings[0].code,"DUPLICATE_FILAMENT_WASTE")
        self.assertTrue(r.blocks_calculation)
    def test_duplicate_tax_blocks(self):
        r=validate_cost_assumptions({"tax_percent":5,"tax_already_included":True})
        self.assertEqual(r.findings[0].code,"DUPLICATE_TAX")
    def test_markup_and_margin_blocks(self):
        self.assertTrue(validate_cost_assumptions({"markup_percent":10,"profit_margin_percent":20}).blocks_calculation)
    def test_electricity_overlap_warns(self):
        r=validate_cost_assumptions({"electricity_in_machine_rate":True,"printer_power_watts":100})
        self.assertEqual(r.status,"warning")
    def test_cost_report_passes(self):
        cost=calculate_print_cost(filament_grams=100,filament_price_per_kg=80,print_hours=2,
            printer_power_watts=100,electricity_price_per_kwh=.3,markup_percent=10,tax_percent=5,quantity=2)
        self.assertEqual(validate_cost_breakdown(cost).status,"passed")
    def test_corrupt_cost_report_detected(self):
        class Broken:
            material_cost=8; additional_material_cost=0; electricity_cost=1; labor_cost=0
            machine_cost=0; other_costs=0; subtotal=999; markup_amount=0; profit_margin_amount=0
            total=999; tax_amount=0; customer_total=999; filament_base_grams=100
            filament_waste_grams=0; total_filament_grams=100; quantity=1; cost_per_item=999
            total_material_cost=8
        self.assertTrue(validate_cost_breakdown(Broken()).blocks_calculation)
    def test_wrong_cost_report_type_rejected(self):
        with self.assertRaises(ValueError): validate_cost_breakdown({})
if __name__=="__main__": unittest.main()
