from pathlib import Path
import tempfile
import unittest
import contextlib
import io
import sys

from hx3d_print_toolkit.slicer_cli import main as slicer_cli_main
from hx3d_print_toolkit.slicer_advanced import (
    analyze_z_progression, check_adapter_version, compare_profile_snapshots,
    classify_slicer_error, diagnose_profile_migration, make_slicer_adapter, parse_material_usage, parse_slicer_log, run_slicer_process,
    redact_slicer_log, snapshot_profile, validate_profile_compatibility,
)


class TestAdvancedSlicerQA(unittest.TestCase):
    def test_advanced_helpers_are_exported_from_package_root(self):
        import hx3d_print_toolkit as package
        self.assertTrue(callable(package.make_slicer_adapter))
        self.assertTrue(callable(package.verify_slicer_qa_bundle))

    def test_builds_cura_adapter_and_capability_list(self):
        adapter = make_slicer_adapter("CuraEngine", "/opt/cura", command_prefix=("wine",))
        self.assertEqual(adapter.name, "curaengine")
        self.assertEqual(adapter.config.command, ("wine", "/opt/cura"))
        self.assertIn("machine-definition-json", adapter.capabilities)

    def test_builds_bambu_and_superslicer_adapters(self):
        self.assertEqual(make_slicer_adapter("Bambu Studio", "bambu").name, "bambu-studio")
        self.assertIn("prusaslicer-compatible", make_slicer_adapter("SuperSlicer", "super").capabilities)

    def test_rejects_unknown_adapter_and_bad_version_range(self):
        with self.assertRaises(ValueError):
            make_slicer_adapter("unknown", "slicer")
        with self.assertRaises(ValueError):
            make_slicer_adapter("cura", "cura", version_min="2.0", version_max="1.0")

    def test_version_range_diagnostics(self):
        adapter = make_slicer_adapter("cura", "cura", version_min="5.0", version_max="5.9")
        self.assertEqual(check_adapter_version(adapter, "Cura 4.13")[0].code,
                         "slicer_version_below_minimum")
        self.assertEqual(check_adapter_version(adapter, "Cura 5.4"), ())
        self.assertEqual(check_adapter_version(adapter, "Cura 6.0")[0].code,
                         "slicer_version_above_maximum")

    def test_profile_validation_detects_nozzle_layer_and_temperature(self):
        findings = validate_profile_compatibility(
            {"nozzle_diameter_mm": 0.4, "layer_height_mm": 0.5,
             "line_width_mm": 0.9, "nozzle_temperature_c": 260},
            printer={"nozzle_min_c": 180, "nozzle_max_c": 240},
        )
        codes = {finding.code for finding in findings}
        self.assertIn("profile_layer_height_out_of_range", codes)
        self.assertIn("profile_line_width_out_of_range", codes)
        self.assertIn("profile_nozzle_temperature_above_range", codes)

    def test_profile_validation_does_not_hide_zero_nozzle_diameter(self):
        findings = validate_profile_compatibility({"nozzle_diameter_mm": 0})
        self.assertIn("profile_nozzle_diameter_invalid", {finding.code for finding in findings})

    def test_version_comparison_normalizes_trailing_zero_components(self):
        adapter = make_slicer_adapter("cura", "cura", version_min="5.0.0")
        self.assertEqual(check_adapter_version(adapter, "Cura 5.0"), ())

    def test_profile_validation_checks_tools_bed_and_support(self):
        findings = validate_profile_compatibility(
            {"extruder_count": 0, "bed_shape": [(0, 0)],
             "support_material": "sometimes", "support_interface_layers": -1}
        )
        self.assertEqual(len(findings), 4)

    def test_material_usage_parses_grams_and_cm3(self):
        usage = parse_material_usage("; filament used: 12.4 g\n; Material used = 3.2 cm3")
        self.assertEqual(usage.grams, 12.4)
        self.assertEqual(usage.volume_cm3, 3.2)

    def test_z_progression_detects_large_and_backwards_steps(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.gcode"
            path.write_text("G90\nG1 Z0.2\nG1 Z0.4\nG1 Z3.0\nG1 Z2.8\n")
            report = analyze_z_progression(path, maximum_layer_height_mm=0.8)
        self.assertEqual(len(report.suspicious_jumps), 1)
        self.assertEqual(len(report.non_monotonic_steps), 1)
        self.assertIn("gcode_suspicious_z_jump", report.warnings)

    def test_z_progression_tracks_relative_z(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "relative.gcode"
            path.write_text("G90\nG1 Z1\nG91\nG1 Z0.2\n")
            report = analyze_z_progression(path)
        self.assertEqual(report.layer_z_values_mm, (1.2,))

    def test_z_progression_handles_inches_and_numbered_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inch-z.gcode"
            path.write_text("N1 G20\nN2 G90\nN3 G1 Z0.01\nN4 G1 Z0.02\n")
            report = analyze_z_progression(path, maximum_layer_height_mm=1.0)
        self.assertEqual(report.layer_z_values_mm, (0.508,))

    def test_log_severity_parsing(self):
        parsed = parse_slicer_log("INFO: ready\nWARNING: slow\nERROR: failed")
        self.assertEqual(parsed, (("INFO", "ready"), ("WARNING", "slow"), ("ERROR", "failed")))

    def test_log_redaction(self):
        text = r"ERROR C:\Users\Alice\secret.ini api_key=abc123 password: hidden"
        redacted = redact_slicer_log(text)
        self.assertNotIn("abc123", redacted)
        self.assertNotIn("hidden", redacted)
        self.assertNotIn("C:\\Users", redacted)

    def test_profile_snapshots_are_deterministic_and_diffable(self):
        first = snapshot_profile({"layer_height": 0.2, "nozzle": 0.4})
        same = snapshot_profile({"nozzle": 0.4, "layer_height": 0.2})
        changed = snapshot_profile({"nozzle": 0.6, "new_key": True})
        self.assertEqual(first.sha256, same.sha256)
        self.assertEqual(compare_profile_snapshots(first, changed),
                         ("removed:layer_height", "added:new_key", "changed:nozzle"))

    def test_rejects_non_finite_profile_snapshot(self):
        with self.assertRaises(ValueError):
            snapshot_profile({"bad": float("nan")})


    def test_cancellable_runner_emits_live_progress_and_isolated_cwd(self):
        events = []
        code = "import os; print('Progress: 25%', flush=True); print('Progress: 80%', flush=True); print(os.getcwd())"
        report = run_slicer_process(
            [sys.executable, "-c", code],
            progress_callback=events.append,
            isolated_working_directory=True,
        )
        self.assertEqual(report.return_code, 0)
        self.assertEqual(events, [25, 80])
        self.assertTrue(report.isolated_working_directory)
        self.assertTrue(report.stdout.strip().startswith("Progress: 25%"))

    def test_cancellable_runner_terminates_requested_process(self):
        calls = {"count": 0}
        def cancel():
            calls["count"] += 1
            return calls["count"] > 5
        report = run_slicer_process(
            [sys.executable, "-c", "import time; print('running', flush=True); time.sleep(10)"],
            cancellation_requested=cancel,
        )
        self.assertTrue(report.cancelled)
        self.assertNotEqual(report.return_code, 0)

    def test_cancellable_runner_rejects_invalid_command(self):
        with self.assertRaises(ValueError):
            run_slicer_process([])

    def test_cancellation_failure_code_and_profile_migration_diagnostics(self):
        cancelled = run_slicer_process(
            [sys.executable, "-c", "import time; time.sleep(10)"],
            cancellation_requested=lambda: True,
        )
        self.assertEqual(cancelled.failure_code, "slicer_cancelled")
        before = snapshot_profile({"nozzle": 0.4})
        after = snapshot_profile({"nozzle": 0.6})
        report = diagnose_profile_migration("2.7.0", "2.8.0", before, after)
        self.assertIn("slicer_version_changed_review_profile", report.warnings)
        self.assertIn("profile_settings_changed_review_compatibility", report.warnings)
        self.assertEqual(report.profile_changes, ("changed:nozzle",))


    def test_pinned_fake_slicer_golden_fixture(self):
        fixture = Path(__file__).parent / "fixtures" / "slicer" / "golden-fake-1.2.3.gcode"
        from hx3d_print_toolkit.slicer import inspect_sliced_gcode
        report = inspect_sliced_gcode(fixture)
        self.assertEqual(report.gcode_sha256,
                         "66ce71cdf779f8951770b7f44956f2beb89893811c5837f8c2b915387fa7e38a")
        self.assertEqual(report.layer_count, 2)
        self.assertEqual(report.estimated_time_seconds, 12.0)

    def test_error_classifier_returns_stable_codes(self):
        self.assertEqual(classify_slicer_error(TimeoutError()), "slicer_timeout")
        self.assertEqual(classify_slicer_error(ValueError("Slicer profile does not exist")),
                         "slicer_profile_invalid")
        self.assertEqual(classify_slicer_error(ValueError("Unable to start executable")),
                         "slicer_executable_unavailable")

    def test_cli_error_contains_machine_readable_code(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = slicer_cli_main(["detect", "--executable", "hx3d-no-such-slicer"])
        self.assertEqual(code, 2)
        payload = __import__("json").loads(output.getvalue())
        self.assertEqual(payload["failure_code"], "slicer_executable_unavailable")

    def test_cli_detect_emits_json(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = slicer_cli_main(["detect", "--executable", sys.executable])
        self.assertEqual(code, 0)
        self.assertTrue(__import__("json").loads(output.getvalue())["success"])


if __name__ == "__main__":
    unittest.main()
