import unittest

from hx3d_print_toolkit import calculate_downtime_impact


class TestDowntimeImpact(unittest.TestCase):
    def test_reports_delayed_output_and_overtime_recovery(self):
        report = calculate_downtime_impact(
            planned_available_hours=160, actual_downtime_hours=10,
            units_per_print_hour=2, contribution_per_unit=15,
            overtime_recovery_hours=4,
        )
        self.assertEqual(report.estimated_units_delayed_or_lost, 20)
        self.assertEqual(report.recoverable_units, 8)
        self.assertEqual(report.net_units_at_risk, 12)
        self.assertEqual(report.estimated_contribution_at_risk, 300)
        self.assertEqual(report.net_contribution_at_risk, 180)
        self.assertEqual(report.downtime_percent, 6.25)

    def test_recovery_is_capped_by_downtime(self):
        report = calculate_downtime_impact(
            planned_available_hours=10, actual_downtime_hours=2,
            units_per_print_hour=3, contribution_per_unit=5,
            overtime_recovery_hours=10,
        )
        self.assertEqual(report.recoverable_units, 6)
        self.assertEqual(report.net_units_at_risk, 0)

    def test_rejects_downtime_above_planned_hours(self):
        with self.assertRaises(ValueError):
            calculate_downtime_impact(
                planned_available_hours=10, actual_downtime_hours=11,
                units_per_print_hour=1, contribution_per_unit=1,
            )


if __name__ == "__main__":
    unittest.main()
