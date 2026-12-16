from pathlib import Path
import sys
import tempfile
import unittest

from hx3d_print_toolkit.slicer import (
    SlicerConfig, detect_slicer, slice_model,
)


FAKE_SLICER = r"""
import pathlib, sys, time
if "--version" in sys.argv:
    print("FakeSlicer 1.2.3")
    raise SystemExit(0)
if "--sleep" in sys.argv:
    time.sleep(2)
if "--fail" in sys.argv:
    print("intentional failure", file=sys.stderr)
    raise SystemExit(7)
if "--no-output" in sys.argv:
    raise SystemExit(0)
output = pathlib.Path(sys.argv[sys.argv.index("--output") + 1])
output.write_text(";TIME:123.5\n;Filament used: 2.75m\nG1 X1 Y1\n", encoding="utf-8")
"""


class TestSlicerAdapter(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.script = self.root / "fake_slicer.py"
        self.script.write_text(FAKE_SLICER, encoding="utf-8")
        self.model = self.root / "part.stl"
        self.model.write_text("solid part\nendsolid part\n", encoding="utf-8")
        self.config = SlicerConfig(command=(sys.executable, str(self.script)))

    def tearDown(self):
        self.temp.cleanup()

    def test_detects_version(self):
        version = detect_slicer(self.config)
        self.assertEqual(version.version_text, "FakeSlicer 1.2.3")

    def test_slices_to_separate_destination_and_reads_metadata(self):
        output = self.root / "out" / "part.gcode"
        events = []
        result = slice_model(self.model, self.config, output_path=output,
                             progress=events.append)
        self.assertTrue(result.success)
        self.assertTrue(output.is_file())
        self.assertEqual(result.estimated_time_seconds, 123.5)
        self.assertEqual(result.filament_used_mm, 2750.0)
        self.assertEqual(events, ["slicing_started", "slicing_completed"])
        self.assertTrue(self.model.exists())

    def test_slices_to_managed_temporary_path_when_no_destination(self):
        result = slice_model(self.model, self.config)
        self.assertTrue(result.success)
        self.assertTrue(Path(result.output_path).is_file())
        Path(result.output_path).unlink()

    def test_process_failure_is_reported_without_output(self):
        config = SlicerConfig(command=(sys.executable, str(self.script), "--fail"))
        result = slice_model(self.model, config)
        self.assertFalse(result.success)
        self.assertEqual(result.return_code, 7)
        self.assertIn("slicer_process_failed", result.warnings)
        self.assertIsNone(result.output_path)

    def test_missing_output_is_reported(self):
        config = SlicerConfig(command=(sys.executable, str(self.script), "--no-output"))
        result = slice_model(self.model, config)
        self.assertFalse(result.success)
        self.assertIn("slicer_output_missing_or_empty", result.warnings)

    def test_timeout_is_enforced(self):
        config = SlicerConfig(
            command=(sys.executable, str(self.script), "--sleep"),
            timeout_seconds=0.2,
        )
        with self.assertRaises(TimeoutError):
            slice_model(self.model, config)

    def test_sliced_artifact_contains_motion_layer_and_bounds_report(self):
        result = slice_model(self.model, self.config)
        artifact = result.artifact
        self.assertEqual(artifact.motion_command_count, 2)
        self.assertEqual(artifact.extrusion_move_count, 2)
        self.assertEqual(artifact.layer_count, 2)
        self.assertEqual(artifact.bounds_min_xyz, (1.0, 1.0, 0.2))
        self.assertEqual(artifact.bounds_max_xyz, (2.0, 2.0, 0.2))
        self.assertEqual(artifact.estimated_time_seconds, 123.5)
        Path(result.output_path).unlink()

    def test_rejects_non_empty_but_motionless_gcode(self):
        script = self.root / "motionless.py"
        script.write_text(
            'import pathlib,sys\\n'
            'if "--version" in sys.argv: print("Fake 1"); raise SystemExit(0)\\n'
            'pathlib.Path(sys.argv[sys.argv.index("--output")+1]).write_text("; header only\\n")\\n',
            encoding="utf-8",
        )
        result = slice_model(self.model, SlicerConfig(command=(sys.executable, str(script))))
        self.assertFalse(result.success)
        self.assertIn("gcode_contains_no_motion_commands", result.warnings)

    def test_inspection_rejects_empty_gcode(self):
        from hx3d_print_toolkit.slicer import inspect_sliced_gcode
        path = self.root / "empty.gcode"
        path.write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing or empty"):
            inspect_sliced_gcode(path)

    def test_rejects_output_that_would_overwrite_profile(self):
        profile = self.root / "profile.ini"
        profile.write_text("profile", encoding="utf-8")
        # Profile and output must remain distinct to avoid clobbering user settings.
        with self.assertRaisesRegex(ValueError, "profile"):
            slice_model(self.model, self.config, output_path=profile, profile_path=profile)

    def test_rejects_missing_model(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            slice_model(self.root / "missing.stl", self.config)

    def test_rejects_unsupported_model_extension(self):
        model = self.root / "part.txt"
        model.write_text("not a model", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "extension"):
            slice_model(model, self.config)

    def test_rejects_source_overwrite(self):
        with self.assertRaisesRegex(ValueError, "differ"):
            slice_model(self.model, self.config, output_path=self.model)

    def test_rejects_missing_profile(self):
        with self.assertRaisesRegex(ValueError, "profile does not exist"):
            slice_model(self.model, self.config, profile_path=self.root / "missing.ini")

    def test_rejects_invalid_configuration(self):
        with self.assertRaisesRegex(ValueError, "non-empty tuple"):
            SlicerConfig(command=())
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            SlicerConfig(command=("slicer",), timeout_seconds=0)

    def test_gcode_metadata_ignores_non_finite_or_unrecognized_values(self):
        from hx3d_print_toolkit.slicer import _gcode_metadata
        path = self.root / "meta.gcode"
        path.write_text(";TIME:nan\n;Filament used: 3.25m\n", encoding="utf-8")
        size, estimate, filament = _gcode_metadata(path)
        self.assertEqual(size, path.stat().st_size)
        self.assertIsNone(estimate)
        self.assertEqual(filament, 3250.0)


if __name__ == "__main__":
    unittest.main()
