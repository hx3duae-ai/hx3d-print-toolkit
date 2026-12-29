from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
import zipfile

from hx3d_print_toolkit.slicer_quality import (
    analyze_gcode_safety, analyze_layer_statistics, compare_slicer_estimates,
    parse_slicer_profile_file, verify_slicer_qa_bundle,
)


class TestSlicerQuality(unittest.TestCase):
    def test_gcode_safety_reports_temperature_feedrate_dwell_and_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "safety.gcode"
            path.write_text(
                "M104 S260\nM140 S90\nG1 X1 Y1 F9000\nG1 X1 Y1 F9000\nG4 P400000\n"
                "M900 S1\n"
            )
            report = analyze_gcode_safety(
                path, maximum_nozzle_temperature_c=250,
                maximum_bed_temperature_c=80, maximum_feedrate_mm_min=8000,
                maximum_dwell_seconds=300, allowed_commands={"M104", "M140", "G1", "G4"},
            )
        codes = set(report.warnings)
        self.assertIn("gcode_nozzle_temperature_exceeds_limit", codes)
        self.assertIn("gcode_bed_temperature_exceeds_limit", codes)
        self.assertIn("gcode_feedrate_exceeds_limit", codes)
        self.assertIn("gcode_excessive_dwell_time", codes)
        self.assertIn("gcode_duplicate_consecutive_motion", codes)
        self.assertEqual(report.unknown_commands, (("M900", 1),))
        self.assertEqual(report.min_feedrate_mm_min, 9000.0)
        self.assertEqual(report.max_feedrate_mm_min, 9000.0)

    def test_profile_file_parses_json_and_ini(self):
        with tempfile.TemporaryDirectory() as directory:
            json_path = Path(directory) / "printer.json"
            json_path.write_text('{"nozzle_diameter_mm": 0.4}')
            ini_path = Path(directory) / "printer.ini"
            ini_path.write_text("[printer]\nnozzle_diameter_mm=0.6\n")
            self.assertEqual(parse_slicer_profile_file(json_path).values["nozzle_diameter_mm"], 0.4)
            self.assertEqual(parse_slicer_profile_file(ini_path).values["printer.nozzle_diameter_mm"], "0.6")

    def test_profile_parser_rejects_non_object_json_and_oversize_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text("[1, 2, 3]")
            with self.assertRaisesRegex(ValueError, "root must be an object"):
                parse_slicer_profile_file(path)
            path.write_text('{"nozzle": 0.4}')
            with self.assertRaisesRegex(ValueError, "size limit"):
                parse_slicer_profile_file(path, maximum_bytes=2)

    def test_estimate_comparison_preserves_missing_values_as_unknown(self):
        report = compare_slicer_estimates(
            estimated_time_seconds=None, actual_time_seconds=50,
            estimated_material_grams=5, actual_material_grams=None,
        )
        self.assertIsNone(report.time_within_tolerance)
        self.assertIsNone(report.material_within_tolerance)

    def test_estimate_comparison_uses_explicit_tolerances(self):
        report = compare_slicer_estimates(
            estimated_time_seconds=100, actual_time_seconds=120,
            estimated_material_grams=10, actual_material_grams=10.5,
            time_tolerance_percent=10, material_tolerance_percent=10,
        )
        self.assertFalse(report.time_within_tolerance)
        self.assertTrue(report.material_within_tolerance)
        self.assertEqual(report.warnings, ("slicer_time_estimate_outside_tolerance",))

    def test_qa_bundle_verification_checks_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "qa.zip"
            payload = b"model-data"
            digest = sha256(payload).hexdigest()
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("original/part.stl", payload)
                archive.writestr("checksums.sha256", f"{digest}  original/part.stl\n")
            report = verify_slicer_qa_bundle(path)
        self.assertTrue(report.valid)
        self.assertEqual(report.verified_files, ("original/part.stl",))

    def test_qa_bundle_verification_rejects_checksum_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("original/part.stl", b"changed")
                archive.writestr("checksums.sha256", f"{'0' * 64}  original/part.stl\n")
            report = verify_slicer_qa_bundle(path)
        self.assertFalse(report.valid)
        self.assertIn("qa_bundle_checksum_mismatch", report.warnings)

    def test_qa_bundle_verification_rejects_traversal_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unsafe.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("../escape", b"x")
                archive.writestr("checksums.sha256", "")
            report = verify_slicer_qa_bundle(path)
        self.assertFalse(report.valid)
        self.assertIn("qa_bundle_unsafe_member_path", report.warnings)

    def test_qa_bundle_verification_rejects_backslash_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unsafe-win.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr(r"..\\escape.txt", b"x")
                archive.writestr("checksums.sha256", "")
            report = verify_slicer_qa_bundle(path)
        self.assertFalse(report.valid)
        self.assertIn("qa_bundle_unsafe_member_path", report.warnings)

    def test_qa_bundle_verification_enforces_uncompressed_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("large.bin", b"x" * 100)
            report = verify_slicer_qa_bundle(path, maximum_uncompressed_bytes=50)
        self.assertIn("qa_bundle_uncompressed_size_limit", report.warnings)

    def test_layer_statistics_count_motion_and_extrusion(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "layers.gcode"
            path.write_text(";LAYER:0\nG0 X0 Y0\nG1 X1 E0.2\n;LAYER:1\nG1 Z0.4 E0.3\n")
            report = analyze_layer_statistics(path)
        self.assertEqual(len(report), 2)
        self.assertEqual(report[0].motion_commands, 2)
        self.assertEqual(report[0].extrusion_commands, 1)


if __name__ == "__main__":
    unittest.main()
