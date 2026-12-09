import math
import tempfile
import unittest
from pathlib import Path

from hx3d_print_toolkit import (
    analyze_gcode,
    analyze_gcode_file,
    calculate_print_cost_from_gcode,
    GCodeToolMaterial,
    calculate_multi_material_print_cost_from_gcode,
)


class TestGCodeAnalysis(unittest.TestCase):

    def test_analyzes_absolute_extrusion_and_travel(self):
        source = """G21
G90
M82
G1 X10 Y0 Z0.2 F3000
G1 X20 E5
G1 X30 E8
G1 X40
;TIME:120
"""
        result = analyze_gcode(source, filament_density_g_cm3=1.24)
        self.assertEqual(result.movement_count, 4)
        self.assertEqual(result.extrusion_move_count, 2)
        self.assertEqual(result.travel_move_count, 2)
        self.assertAlmostEqual(result.total_xy_distance_mm, 40)
        self.assertAlmostEqual(result.total_extrusion_length_mm, 8)
        self.assertAlmostEqual(result.filament_volume_mm3, math.pi * (1.75 / 2) ** 2 * 8)
        self.assertAlmostEqual(result.filament_mass_grams, result.filament_volume_mm3 * 1.24 / 1000)
        self.assertEqual(result.estimated_time_seconds, 120)
        self.assertEqual(result.layer_count, 1)

    def test_counts_extruder_only_moves(self):
        result = analyze_gcode("""M83
G1 E2
G1 E-0.5
""")
        self.assertEqual(result.movement_count, 0)
        self.assertEqual(result.extrusion_move_count, 1)
        self.assertAlmostEqual(result.total_extrusion_length_mm, 2)
        self.assertAlmostEqual(result.total_retraction_length_mm, 0.5)

    def test_tracks_relative_extrusion_and_retraction(self):
        result = analyze_gcode("""M83
G1 E5
G1 E-1
G1 E2
""")
        self.assertAlmostEqual(result.total_extrusion_length_mm, 7)
        self.assertAlmostEqual(result.total_retraction_length_mm, 1)
        self.assertAlmostEqual(result.net_extrusion_length_mm, 6)

    def test_tracks_absolute_extrusion_retraction_and_g92(self):
        result = analyze_gcode("""M82
G1 E10
G1 E8
G1 E12
G92 E0
G1 E3
""")
        self.assertAlmostEqual(result.total_extrusion_length_mm, 17)
        self.assertAlmostEqual(result.total_retraction_length_mm, 2)
        self.assertAlmostEqual(result.net_extrusion_length_mm, 15)

    def test_tracks_multiple_tools_independently(self):
        result = analyze_gcode("""M82
G1 E5
T1
G1 E3
T0
G1 E7
""")
        self.assertEqual([item.tool for item in result.tools], [0, 1])
        self.assertAlmostEqual(result.tools[0].extrusion_length_mm, 7)
        self.assertAlmostEqual(result.tools[1].extrusion_length_mm, 3)

    def test_converts_inches_to_millimeters(self):
        result = analyze_gcode("""G20
M83
G1 X1 E1
""")
        self.assertAlmostEqual(result.total_xy_distance_mm, 25.4)
        self.assertAlmostEqual(result.total_extrusion_length_mm, 25.4)

    def test_tracks_relative_xyz_positions(self):
        result = analyze_gcode("""G91
G1 X10
G1 X5 Y2
G1 Z0.2
""")
        self.assertAlmostEqual(result.total_xy_distance_mm, 10 + math.sqrt(29))
        self.assertAlmostEqual(result.max_z_height_mm, 0.2)

    def test_prefers_slicer_layer_markers(self):
        result = analyze_gcode(""";LAYER:0
G1 Z0.2
;LAYER:1
G1 Z0.4
;LAYER:2
""")
        self.assertEqual(result.layer_count, 3)

    def test_detects_layer_changes_from_z_when_markers_absent(self):
        result = analyze_gcode("""G1 Z0.2
G1 Z0.4
G1 Z0.6
""")
        self.assertEqual(result.layer_count, 3)

    def test_parses_slicer_estimated_time_comment(self):
        result = analyze_gcode("; estimated printing time (normal mode) = 1h 2m 3s")
        self.assertEqual(result.estimated_time_seconds, 3723)

    def test_ignores_comments_and_unknown_commands(self):
        result = analyze_gcode("""; G1 X999 E999
M104 S200
G1 X2 ; move
""")
        self.assertAlmostEqual(result.total_xy_distance_mm, 2)
        self.assertEqual(result.total_extrusion_length_mm, 0)

    def test_validates_filament_parameters(self):
        for diameter in (0, -1, math.nan, math.inf):
            with self.subTest(diameter=diameter):
                with self.assertRaises(ValueError):
                    analyze_gcode("G1 E1", filament_diameter_mm=diameter)
        with self.assertRaises(ValueError):
            analyze_gcode("G1 E1", filament_density_g_cm3=0)

    def test_rejects_non_numeric_filament_properties(self):
        with self.assertRaisesRegex(ValueError, "filament_diameter_mm"):
            analyze_gcode("G1 E1", filament_diameter_mm=None)
        with self.assertRaisesRegex(ValueError, "filament_density_g_cm3"):
            analyze_gcode("G1 E1", filament_density_g_cm3="unknown")

    def test_rejects_filament_area_overflow(self):
        with self.assertRaisesRegex(ValueError, "cross-sectional area"):
            analyze_gcode("""M83
G1 E1
""", filament_diameter_mm=1e308)

    def test_rejects_non_utf8_data(self):
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            analyze_gcode(bytes([255, 254]))

    def test_supports_line_numbers_and_checksums(self):
        result = analyze_gcode("""N1 M83*0
N2 G1 X5 E2*0
""")
        self.assertAlmostEqual(result.total_xy_distance_mm, 5)
        self.assertAlmostEqual(result.total_extrusion_length_mm, 2)

    def test_integrates_gcode_filament_with_full_cost_engine(self):
        report = calculate_print_cost_from_gcode(
            """M83
G1 E10
;TIME:3600
""",
            filament_price_per_kg=80,
            printer_power_watts=100,
            electricity_price_per_kwh=0.30,
            filament_density_g_cm3=1.24,
            print_hours=1,
            markup_percent=10,
        )
        expected_grams = math.pi * (1.75 / 2) ** 2 * 10 * 1.24 / 1000
        self.assertAlmostEqual(report.analysis.filament_mass_grams, expected_grams)
        self.assertAlmostEqual(report.cost.material_cost, expected_grams / 1000 * 80)
        self.assertAlmostEqual(report.cost.energy_kwh, 0.1)
        self.assertAlmostEqual(report.cost.total, report.cost.subtotal * 1.1)

    def test_uses_slicer_time_when_print_hours_not_supplied(self):
        report = calculate_print_cost_from_gcode(
            """M83
G1 E10
;TIME:3600
""",
            filament_price_per_kg=80,
            printer_power_watts=100,
            electricity_price_per_kwh=0.30,
            filament_density_g_cm3=1.24,
        )
        self.assertAlmostEqual(report.cost.energy_kwh, 0.1)

    def test_requires_print_time_when_slicer_metadata_is_missing(self):
        with self.assertRaisesRegex(ValueError, "print_hours is required"):
            calculate_print_cost_from_gcode(
                "M83",
                filament_price_per_kg=80,
                printer_power_watts=100,
                electricity_price_per_kwh=0.30,
                filament_density_g_cm3=1.24,
            )

    def test_combines_gcode_and_cost_reports(self):
        report = calculate_print_cost_from_gcode(
            """M83
G1 E10
;TIME:3600
""",
            filament_price_per_kg=80,
            printer_power_watts=100,
            electricity_price_per_kwh=0.30,
            filament_density_g_cm3=1.24,
        ).to_dict()
        self.assertIn("gcode", report)
        self.assertIn("cost", report)
        self.assertIn("filament_mass_grams", report["gcode"])
        self.assertIn("customer_total", report["cost"])


    def test_prices_each_gcode_tool_with_its_own_material_profile(self):
        report = calculate_multi_material_print_cost_from_gcode(
            """M82
G1 E10
T1
G1 E20
;TIME:3600
""",
            tool_materials={
                0: GCodeToolMaterial("PLA Black", 80, 1.24, 1.75, 5),
                1: GCodeToolMaterial("PETG White", 100, 1.27, 1.75, 0),
            },
            printer_power_watts=100,
            electricity_price_per_kwh=0.30,
        )
        self.assertEqual([line.name for line in report.materials.items], ["PLA Black", "PETG White"])
        self.assertGreater(report.materials.items[0].waste_grams, 0)
        self.assertEqual(report.materials.items[1].waste_grams, 0)
        self.assertAlmostEqual(
            report.cost.additional_material_cost,
            report.materials.total_material_cost,
        )
        self.assertAlmostEqual(
            report.cost.total_material_cost,
            report.materials.total_material_cost,
        )

    def test_requires_profile_for_every_extruding_tool(self):
        with self.assertRaisesRegex(ValueError, "Missing material profile for G-code tool 1"):
            calculate_multi_material_print_cost_from_gcode(
                """M82
G1 E10
T1
G1 E20
""",
                tool_materials={
                    0: GCodeToolMaterial("PLA Black", 80, 1.24),
                },
                printer_power_watts=100,
                electricity_price_per_kwh=0.30,
                print_hours=1,
            )

    def test_rejects_empty_or_invalid_tool_material_mapping(self):
        with self.assertRaisesRegex(ValueError, "non-empty mapping"):
            calculate_multi_material_print_cost_from_gcode(
                "M83",
                tool_materials={},
                printer_power_watts=100,
                electricity_price_per_kwh=0.30,
                print_hours=1,
            )
        with self.assertRaisesRegex(ValueError, "GCodeToolMaterial"):
            calculate_multi_material_print_cost_from_gcode(
                "M83",
                tool_materials={0: "PLA"},
                printer_power_watts=100,
                electricity_price_per_kwh=0.30,
                print_hours=1,
            )


    def test_rejects_invalid_numeric_tool_material_profile(self):
        with self.assertRaisesRegex(ValueError, "Invalid numeric material properties"):
            calculate_multi_material_print_cost_from_gcode(
                """M83
G1 E10
""",
                tool_materials={0: GCodeToolMaterial("PLA", 80, "unknown")},
                printer_power_watts=100,
                electricity_price_per_kwh=0.30,
                print_hours=1,
            )

    def test_returns_combined_multi_material_cost_report(self):
        report = calculate_multi_material_print_cost_from_gcode(
            """M83
G1 E10
;TIME:3600
""",
            tool_materials={0: GCodeToolMaterial("PLA", 80, 1.24)},
            printer_power_watts=100,
            electricity_price_per_kwh=0.30,
        ).to_dict()
        self.assertIn("gcode", report)
        self.assertIn("materials", report)
        self.assertIn("cost", report)

    def test_reads_gcode_file_from_disk(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.gcode"
            path.write_text("M83\nG1 E4\n", encoding="utf-8")
            result = analyze_gcode_file(path)
        self.assertAlmostEqual(result.total_extrusion_length_mm, 4)

    def test_returns_json_friendly_report(self):
        report = analyze_gcode("M83\nG1 E2\n").to_dict()
        self.assertEqual(report["total_extrusion_length_mm"], 2)
        self.assertEqual(report["tools"][0]["tool"], 0)

    def test_rejects_negative_tool_number(self):
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            analyze_gcode("T-1")


if __name__ == "__main__":
    unittest.main()
