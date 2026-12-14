import unittest

from hx3d_print_toolkit import (
    EnergyProcessStep, calculate_process_energy,
    analyze_printer_reliability, FleetPrinter, FleetJob, schedule_fleet_jobs,
    MaterialChangeoverRule, analyze_material_changeovers,
    LeadTimeStage, estimate_production_lead_time,
    calculate_dimensional_weight, ShippingServiceOffer, compare_shipping_offers,
    OverheadDriver, allocate_overhead, FeeLayer, calculate_fee_stack,
    calculate_price_floor, SalesPeriod, analyze_sales_trends,
    plan_quality_inspection,
)


class TestProductionAndCommercialWaveTwo(unittest.TestCase):
    def test_auxiliary_process_energy(self):
        report = calculate_process_energy([
            EnergyProcessStep("Dryer", 300, 2, 1),
            EnergyProcessStep("UV", 50, 1, 2),
        ], electricity_price_per_kwh=.3)
        self.assertAlmostEqual(report.total_energy_kwh, .7)
        self.assertAlmostEqual(report.total_electricity_cost, .21)
        self.assertAlmostEqual(report.total_hours, 4)

    def test_reliability_metrics(self):
        report = analyze_printer_reliability(
            operating_hours=900, failure_count=3, downtime_hours=15,
            repair_cost_total=120,
        )
        self.assertEqual(report.mtbf_hours, 300)
        self.assertEqual(report.mttr_hours, 5)
        self.assertAlmostEqual(report.availability_percent, 900/915*100)
        self.assertAlmostEqual(report.repair_cost_per_operating_hour, 120/900)

    def test_fleet_scheduler_assigns_only_compatible_printers(self):
        report = schedule_fleet_jobs(
            printers=[
                FleetPrinter("A", ("PLA",)),
                FleetPrinter("B", ("PLA", "PETG")),
            ],
            jobs=[
                FleetJob("J1", {"A": 4, "B": 3}, ("PETG",), due_hour=5, priority=5),
                FleetJob("J2", {"A": 2}, ("PLA",), due_hour=6, priority=3),
                FleetJob("J3", {"A": 1, "B": 1}, ("ABS",)),
            ],
        )
        self.assertEqual(len(report.assignments), 2)
        self.assertEqual(report.assignments[0].printer_name, "B")
        self.assertEqual(report.assignments[1].printer_name, "A")
        self.assertEqual(report.unassigned_job_ids, ("J3",))
        self.assertEqual(report.missed_deadline_jobs, 0)

    def test_material_changeover_purge_and_labor_cost(self):
        report = analyze_material_changeovers(
            ["PLA Black", "PLA White", "PETG"],
            [
                MaterialChangeoverRule("PLA Black", "PLA White", 10, 2, 80, 20),
                MaterialChangeoverRule("PLA White", "PETG", 15, 5, 100, 20),
            ],
        )
        self.assertEqual(report.total_changeover_minutes, 25)
        self.assertEqual(report.total_purge_grams, 7)
        self.assertAlmostEqual(report.total_changeover_cost, 8.9933333333)

    def test_changeover_requires_explicit_transition_rule(self):
        with self.assertRaises(ValueError):
            analyze_material_changeovers(["PLA", "PETG"], [])

    def test_production_lead_time_sums_serial_and_calendar_delays(self):
        report = estimate_production_lead_time(
            [LeadTimeStage("Print", 1), LeadTimeStage("Finish", 2),
             LeadTimeStage("QC", .5)],
            queue_wait_hours=5, non_working_hours=12, working_hours_per_day=8,
        )
        self.assertEqual(report.total_processing_hours, 3.5)
        self.assertEqual(report.elapsed_hours, 20.5)
        self.assertEqual(report.estimated_working_days, 1.0625)

    def test_dimensional_weight_uses_greater_weight_and_rounding(self):
        report = calculate_dimensional_weight(
            length_cm=40, width_cm=30, height_cm=20,
            actual_weight_kg=4.2, divisor_cm3_per_kg=5000,
            rounding_increment_kg=.5,
        )
        self.assertEqual(report.dimensional_weight_kg, 4.8)
        self.assertEqual(report.billable_weight_kg, 5)
        self.assertEqual(report.weight_basis, "dimensional")

    def test_shipping_quote_comparison_separates_cost_and_speed(self):
        report = compare_shipping_offers([
            ShippingServiceOffer("Fast", 20, 2, 3, 1, 2, True),
            ShippingServiceOffer("Economy", 15, 5, 0, 0, 4, False),
        ])
        self.assertEqual(report.lowest_cost_provider, "Economy")
        self.assertEqual(report.fastest_provider, "Fast")
        self.assertEqual(report.offers[0].total_cost, 20)

    def test_overhead_allocation_is_proportional(self):
        report = allocate_overhead(
            total_overhead=120,
            drivers=[OverheadDriver("Stand", 6), OverheadDriver("Clip", 4)],
        )
        self.assertAlmostEqual(report.allocations[0].allocated_overhead, 72)
        self.assertAlmostEqual(report.allocations[1].allocated_overhead, 48)

    def test_fee_stack_combines_percentage_and_fixed_fees(self):
        report = calculate_fee_stack(
            transaction_amount=1000, transaction_count=2,
            layers=[FeeLayer("Gateway", 2.9, 1), FeeLayer("Marketplace", 5, 0)],
        )
        self.assertEqual(report.total_fees, 81)
        self.assertEqual(report.net_after_fees, 919)
        self.assertEqual(report.effective_fee_percent, 8.1)

    def test_price_floor_solves_target_margin_after_percent_fees(self):
        report = calculate_price_floor(
            direct_cost=100, allocated_overhead=10, fixed_fees_per_unit=2,
            payment_fee_percent=3, marketplace_fee_percent=5,
            target_margin_percent=20, tax_percent=5,
        )
        self.assertAlmostEqual(report.minimum_pre_tax_price, 155.5555555556)
        self.assertAlmostEqual(report.estimated_profit_margin_percent, 20)
        self.assertAlmostEqual(report.customer_total, report.minimum_pre_tax_price*1.05)

    def test_sales_trend_revenue_growth_and_period_profit(self):
        report = analyze_sales_trends([
            SalesPeriod("Jan", 100, 60, 10),
            SalesPeriod("Feb", 150, 90, 15),
        ])
        self.assertEqual(report.total_revenue, 250)
        self.assertEqual(report.total_profit, 100)
        self.assertEqual(report.revenue_growth_percent, 50)
        self.assertEqual(report.unit_growth_percent, 50)
        self.assertEqual(report.best_period, "Feb")
        self.assertEqual(report.worst_period, "Jan")

    def test_quality_inspection_sample_and_detection_probability(self):
        report = plan_quality_inspection(
            lot_quantity=100, sample_percent=10,
            inspection_minutes_per_unit=3, labor_rate_per_hour=30,
            assumed_defect_prevalence_percent=5,
        )
        self.assertEqual(report.sample_quantity, 10)
        self.assertEqual(report.total_inspection_hours, .5)
        self.assertEqual(report.estimated_inspection_cost, 15)
        self.assertAlmostEqual(report.probability_detect_at_least_one_defect_percent,
                               (1-.95**10)*100)


if __name__ == "__main__":
    unittest.main()
