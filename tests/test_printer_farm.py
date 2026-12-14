import unittest

from hx3d_print_toolkit import PrinterFarmProfile, allocate_print_hours


class TestPrinterFarmAllocation(unittest.TestCase):
    def test_allocates_to_lowest_hourly_operating_cost_first(self):
        plan = allocate_print_hours(
            required_hours=12,
            printers=[
                PrinterFarmProfile("A", 5, 0.5, 100, 0.3),
                PrinterFarmProfile("B", 10, 1.0, 200, 0.3),
                PrinterFarmProfile("C", 10, 0.2, 300, 0.1),
            ],
        )
        self.assertTrue(plan.fully_allocated)
        self.assertEqual(plan.allocated_hours, 12)
        self.assertEqual(plan.allocations[0].printer_name, "C")
        self.assertEqual(plan.allocations[0].assigned_hours, 10)
        self.assertEqual(plan.allocations[1].printer_name, "A")
        self.assertEqual(plan.allocations[1].assigned_hours, 2)
        self.assertAlmostEqual(plan.total_operating_cost, 3.36)

    def test_reports_unallocated_hours_when_capacity_is_insufficient(self):
        plan = allocate_print_hours(
            required_hours=10,
            printers=[PrinterFarmProfile("Only", 4, 1)],
        )
        self.assertFalse(plan.fully_allocated)
        self.assertEqual(plan.unallocated_hours, 6)

    def test_rejects_duplicate_printer_names(self):
        with self.assertRaises(ValueError):
            allocate_print_hours(
                required_hours=1,
                printers=[PrinterFarmProfile("A", 2), PrinterFarmProfile("a", 2)],
            )


if __name__ == "__main__":
    unittest.main()
