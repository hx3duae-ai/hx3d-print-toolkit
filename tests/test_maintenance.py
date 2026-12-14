import unittest

from hx3d_print_toolkit import MaintenanceInterval, plan_preventive_maintenance


class TestMaintenancePlan(unittest.TestCase):
    def test_classifies_upcoming_due_and_overdue(self):
        report = plan_preventive_maintenance(
            printer_name="P2S", current_print_hours=1050,
            intervals=[
                MaintenanceInterval("Grease rails", 500, 600, 15, 0.5),
                MaintenanceInterval("Replace nozzle", 300, 400, 35, 1),
                MaintenanceInterval("Belt inspection", 1000, 1000, 5, 0.25),
            ],
        )
        self.assertEqual(report.overdue_tasks, 1)
        self.assertEqual(report.tasks_due_now, 1)
        self.assertAlmostEqual(report.total_estimated_cost, 40)
        self.assertAlmostEqual(report.total_downtime_hours, 1.25)
        statuses = {item.task_name: item.status for item in report.due_items}
        self.assertEqual(statuses["Replace nozzle"], "overdue")
        self.assertEqual(statuses["Grease rails"], "due_now")
        self.assertEqual(statuses["Belt inspection"], "upcoming")

    def test_rejects_service_reading_ahead_of_meter(self):
        with self.assertRaises(ValueError):
            plan_preventive_maintenance(
                printer_name="P", current_print_hours=100,
                intervals=[MaintenanceInterval("Belt", 500, 101)],
            )


if __name__ == "__main__":
    unittest.main()
