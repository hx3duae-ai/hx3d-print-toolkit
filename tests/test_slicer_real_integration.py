"""Opt-in integration tests against a locally installed real slicer binary.

Set HX3D_REAL_SLICER to the executable path to enable. CI does not install a
vendor slicer and therefore skips this test by default.
"""
import os
from pathlib import Path
import tempfile
import unittest

from hx3d_print_toolkit.slicer import ExternalSlicerConfig, slice_model


EXECUTABLE = os.environ.get("HX3D_REAL_SLICER")


@unittest.skipUnless(EXECUTABLE, "set HX3D_REAL_SLICER to run a real slicer integration")
class TestInstalledSlicerIntegration(unittest.TestCase):
    def test_tiny_stl_produces_motion_gcode(self):
        fixture = Path(__file__).parent / "fixtures" / "slicer" / "tiny-triangle.stl"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "tiny.gcode"
            result = slice_model(
                fixture,
                ExternalSlicerConfig(command=(EXECUTABLE,), timeout_seconds=180),
                output_path=output,
            )
            self.assertTrue(result.success, result.warnings)
            self.assertGreater(result.artifact.motion_command_count, 0)
            self.assertGreater(result.artifact.file_bytes, 0)


if __name__ == "__main__":
    unittest.main()
