import unittest

from hx3d_print_toolkit import (
    compare_slicer_configs, extract_filament_profile, extract_printer_profile,
    parse_slicer_config,
)


class TestSlicerProfiles(unittest.TestCase):
    def test_auto_detects_json_and_flattens_nested_values(self):
        config = parse_slicer_config('{"printer":{"name":"HX Printer","nozzle_diameter":0.4},"enabled":true}')
        self.assertEqual(config.format, "json")
        self.assertEqual(config.get("printer.name"), "HX Printer")
        self.assertEqual(config.get("enabled"), "true")

    def test_parses_ini_sections_and_comments(self):
        config = parse_slicer_config("; comment\n[printer]\nname = Sample\nnozzle_diameter = 0.4\n")
        self.assertEqual(config.format, "ini")
        self.assertEqual(config.get("printer.name"), "Sample")
        self.assertEqual(config.sections, ("printer",))

    def test_duplicate_key_is_reported_and_last_value_wins(self):
        config = parse_slicer_config("[filament]\ndensity=1.24\ndensity=1.27\n")
        self.assertEqual(config.get("filament.density"), "1.27")
        self.assertIn("DUPLICATE_KEY", {x.code for x in config.findings})

    def test_unparsed_lines_are_reported_without_crashing(self):
        config = parse_slicer_config("[printer]\nthis is not a setting\n")
        self.assertIn("UNPARSED_LINE", {x.code for x in config.findings})

    def test_extracts_printer_profile_conservatively(self):
        config = parse_slicer_config(
            "[printer]\nname=Test Machine\nprinter_model=Model X\n"
            "nozzle_diameter=0.4\nfilament_diameter=1.75\n"
            "bed_shape=0x0,220x0,220x220,0x220\nmax_print_height=250\n"
        )
        profile = extract_printer_profile(config)
        self.assertEqual(profile.name, "Test Machine")
        self.assertEqual(profile.model, "Model X")
        self.assertEqual(profile.nozzle_diameter_mm, 0.4)
        self.assertEqual(profile.filament_diameter_mm, 1.75)
        self.assertEqual(profile.max_print_height_mm, 250)
        self.assertEqual(profile.bed_size_mm, (220.0, 220.0))

    def test_extracts_filament_profile_without_inventing_density(self):
        config = parse_slicer_config(
            "[filament]\nname=PLA Basic\nfilament_type=PLA\n"
            "filament_diameter=1.75\nnozzle_temperature=205,215\n"
            "bed_temperature=55\n"
        )
        profile = extract_filament_profile(config)
        self.assertEqual(profile.name, "PLA Basic")
        self.assertEqual(profile.material_type, "PLA")
        self.assertEqual(profile.nozzle_temperature_c, (205.0, 215.0))
        self.assertIsNone(profile.density_g_cm3)

    def test_comparison_reports_conflicts_and_missing_keys(self):
        left = parse_slicer_config("[printer]\nnozzle=0.4\nmodel=A\n")
        right = parse_slicer_config("[printer]\nnozzle=0.6\nname=B\n")
        report = compare_slicer_configs(left, right)
        self.assertEqual(report.conflict_count, 1)
        kinds = {item.kind for item in report.differences}
        self.assertEqual(kinds, {"different", "left_missing", "right_missing"})

    def test_comparison_ignores_case_and_whitespace(self):
        left = parse_slicer_config("key = PLA\n")
        right = parse_slicer_config("key=pla\n")
        self.assertEqual(compare_slicer_configs(left, right).differences, ())

    def test_rejects_invalid_inputs_and_formats(self):
        for value in (None, 4):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_slicer_config(value)
        with self.assertRaises(ValueError):
            parse_slicer_config("{}", format="unknown")
        with self.assertRaises(ValueError):
            parse_slicer_config(b"\xff")

    def test_enforces_size_limit(self):
        with self.assertRaisesRegex(ValueError, "too large"):
            parse_slicer_config("x=12345", max_bytes=3)

    def test_invalid_profile_argument_is_rejected(self):
        with self.assertRaises(ValueError):
            extract_printer_profile("not a config")
        with self.assertRaises(ValueError):
            extract_filament_profile(None)


if __name__ == "__main__":
    unittest.main()
