import unittest

from hx3d_print_toolkit import analyze_gcode, compare_print_estimates


class TestPrintEstimateComparison(unittest.TestCase):
    def test_detects_filament_and_time_deviation(self):
        analysis = analyze_gcode(
            ";TIME:120\nG21\nG90\nM82\nG1 X10 E100\n",
            filament_density_g_cm3=1.24,
        )
        report = compare_print_estimates(
            analysis, slicer_filament_grams=0.29,
            slicer_time_seconds=100, tolerance_percent=5,
        )
        self.assertEqual(report.status, "warning")
        self.assertEqual(report.mismatch_count, 1)
        self.assertFalse(report.time.within_tolerance)
        self.assertTrue(report.filament.within_tolerance)

    def test_unavailable_gcode_metadata_stays_unavailable(self):
        analysis = analyze_gcode("G21\nG90\nM82\nG1 X10 E10\n")
        report = compare_print_estimates(analysis, slicer_filament_grams=1, slicer_time_seconds=60)
        self.assertIsNone(report.filament)
        self.assertIsNone(report.time)
        self.assertEqual(report.status, "passed")

    def test_rejects_invalid_tolerance(self):
        analysis = analyze_gcode("G21\n")
        with self.assertRaises(ValueError):
            compare_print_estimates(analysis, tolerance_percent=-1)


if __name__ == "__main__":
    unittest.main()
