import unittest

from hx3d_print_toolkit import (
    DimensionMeasurement, inspect_dimensions, calculate_shrink_compensation,
    CalibrationObservation, estimate_calibration_adjustment, ToleranceDimension,
    calculate_tolerance_stack_up, calculate_finite_lot_detection_probability,
    SpoolStock, JobMaterialNeed, allocate_spool_stock, assess_spool_sufficiency,
    compare_material_substitution, MaterialEmissionInput, calculate_material_carbon_footprint,
    RectangularPart, pack_rectangular_parts, calculate_plate_area_utilization,
    AssemblyComponent, calculate_assembly_cost, ProcessCapacity, analyze_process_bottleneck,
    plan_production_batches, estimate_delivery_buffer, analyze_supplier_performance,
    ProductionOrderPriority, prioritize_production_orders, WIPItem, analyze_wip_age,
    analyze_cost_sensitivity, calculate_cost_of_quality, calculate_idle_energy,
    PaymentMilestone, plan_payment_milestones, ServiceLevelOrder,
    analyze_order_service_level, calculate_economic_order_quantity,
)


class TestDimensionalQualityWave(unittest.TestCase):
    def test_dimension_inspection_flags_out_of_tolerance(self):
        report = inspect_dimensions([
            DimensionMeasurement("width", 20, 20.1, .2, .2),
            DimensionMeasurement("height", 10, 10.4, .2, .2),
        ])
        self.assertEqual(report.passed_count, 1)
        self.assertEqual(report.failed_count, 1)
        self.assertFalse(report.overall_passed)

    def test_shrink_compensation_is_directional(self):
        report = calculate_shrink_compensation(
            target_x_mm=100, target_y_mm=50, target_z_mm=20,
            shrink_x_percent=1, shrink_y_percent=2,
        )
        self.assertAlmostEqual(report.compensated_x_mm, 100 / .99)
        self.assertAlmostEqual(report.compensated_y_mm, 50 / .98)
        self.assertEqual(report.compensated_z_mm, 20)

    def test_shrink_rejects_one_hundred_percent(self):
        with self.assertRaises(ValueError):
            calculate_shrink_compensation(target_x_mm=1, target_y_mm=1, target_z_mm=1, shrink_x_percent=100)

    def test_calibration_adjustment_reports_axis_offset(self):
        report = estimate_calibration_adjustment([
            CalibrationObservation("x", 100, 99.8),
            CalibrationObservation("x", 50, 49.9),
            CalibrationObservation("y", 20, 20.1),
        ])
        self.assertAlmostEqual(report.axes[0].mean_offset_mm, .15)
        self.assertEqual(report.axes[0].observation_count, 2)
        self.assertAlmostEqual(report.axes[1].mean_offset_mm, -.1)

    def test_tolerance_stack_has_worst_case_and_rss(self):
        report = calculate_tolerance_stack_up([
            ToleranceDimension("A", 10, .1, .1),
            ToleranceDimension("B", 5, .2, .2),
        ])
        self.assertEqual(report.nominal_total_mm, 15)
        self.assertAlmostEqual(report.worst_case_plus_mm, .3)
        self.assertAlmostEqual(report.root_sum_square_plus_mm, (.05) ** .5)
        self.assertAlmostEqual(report.lower_limit_mm, 14.7)

    def test_dimension_inspection_rejects_integer_float_overflow(self):
        with self.assertRaises(ValueError):
            inspect_dimensions([
                DimensionMeasurement("width", 10**1000, 10, 1, 1),
            ])

    def test_finite_lot_detection_is_without_replacement(self):
        report = calculate_finite_lot_detection_probability(
            lot_quantity=10, known_defective_quantity=2, sample_quantity=3,
        )
        self.assertAlmostEqual(report.probability_detect_at_least_one_percent, (1 - 56 / 120) * 100)
        self.assertAlmostEqual(report.probability_miss_all_percent, (56 / 120) * 100)


class TestMaterialPlanningWave(unittest.TestCase):
    def test_spool_sufficiency_rejects_integer_float_overflow(self):
        with self.assertRaises(ValueError):
            assess_spool_sufficiency(
                available_grams=10**1000, required_grams=1,
            )

    def test_spool_sufficiency_includes_purge_and_reserve(self):
        report = assess_spool_sufficiency(
            available_grams=120, required_grams=100, purge_grams=5, reserve_percent=10,
        )
        self.assertAlmostEqual(report.total_required_grams, 115.5)
        self.assertTrue(report.sufficient)

    def test_spool_allocation_supports_multiple_materials_for_one_job(self):
        report = allocate_spool_stock(
            spools=[
                SpoolStock("S1", "PLA", 300),
                SpoolStock("S2", "PLA", 200),
                SpoolStock("S3", "PETG", 100),
            ],
            jobs=[
                JobMaterialNeed("J1", "PLA", 350),
                JobMaterialNeed("J1", "PETG", 50),
                JobMaterialNeed("J2", "PLA", 150),
            ],
        )
        self.assertTrue(report.all_jobs_covered)
        self.assertEqual(report.total_uncovered_grams, 0)
        self.assertEqual(len(report.allocations), 4)
        self.assertEqual(dict(report.remaining_spool_grams)["S2"], 0)

    def test_spool_allocation_reports_shortfall(self):
        report = allocate_spool_stock(
            spools=[SpoolStock("S1", "PLA", 50)],
            jobs=[JobMaterialNeed("J1", "PLA", 80)],
        )
        self.assertFalse(report.all_jobs_covered)
        self.assertEqual(report.job_coverage[0].uncovered_grams, 30)

    def test_material_substitution_compares_total_cost_not_compatibility(self):
        report = compare_material_substitution(
            base_material="PLA", candidate_material="PETG", required_grams=200,
            base_price_per_kg=80, candidate_price_per_kg=95,
            candidate_process_adjustment=1,
        )
        self.assertAlmostEqual(report.base_total_cost, 16)
        self.assertAlmostEqual(report.candidate_total_cost, 20)
        self.assertEqual(report.cheaper_option, "base")

    def test_material_carbon_footprint_uses_supplied_factors(self):
        report = calculate_material_carbon_footprint(
            [MaterialEmissionInput("PLA", 100, 2)],
            electricity_kwh=1, electricity_factor_kg_co2e_per_kwh=.4, good_units=2,
        )
        self.assertAlmostEqual(report.total_kg_co2e, .6)
        self.assertAlmostEqual(report.kg_co2e_per_good_unit, .3)


class TestProductionPlanningWave(unittest.TestCase):
    def test_rectangular_plate_packing_places_a_simple_shelf(self):
        report = pack_rectangular_parts([
            RectangularPart("A", 50, 30, 2),
            RectangularPart("B", 60, 50, 1),
        ], bed_width_mm=100, bed_depth_mm=80)
        self.assertEqual(report.placed_count, 3)
        self.assertEqual(report.unplaced_count, 0)
        self.assertEqual(report.placements[2].y_mm, 30)

    def test_plate_packing_rejects_integer_float_overflow(self):
        with self.assertRaises(ValueError):
            pack_rectangular_parts(
                [RectangularPart("A", 10, 10)],
                bed_width_mm=10**1000, bed_depth_mm=100,
            )

    def test_plate_area_utilization_is_explicitly_area_only(self):
        report = calculate_plate_area_utilization(
            [RectangularPart("A", 25, 20, 2)], bed_width_mm=100, bed_depth_mm=100,
        )
        self.assertEqual(report.utilization_percent, 10)
        self.assertIn("Area-only", report.limitation)

    def test_assembly_cost_includes_components_labor_and_setup(self):
        report = calculate_assembly_cost(
            [AssemblyComponent("Bolts", 4, .5), AssemblyComponent("Shell", 1, 3)],
            assembly_quantity=10, labor_minutes_per_assembly=6,
            labor_rate_per_hour=30, setup_cost=5, other_costs=2,
        )
        self.assertEqual(report.component_cost_total, 50)
        self.assertEqual(report.labor_cost_total, 30)
        self.assertEqual(report.total_batch_cost, 87)
        self.assertEqual(report.cost_per_assembly, 8.7)

    def test_process_bottleneck_finds_lowest_good_output_capacity(self):
        report = analyze_process_bottleneck([
            ProcessCapacity("Print", 10, 30),
            ProcessCapacity("Assembly", 4, 10),
        ], requested_units=22)
        self.assertEqual(report.bottleneck_stage, "Print")
        self.assertEqual(report.maximum_good_units, 20)
        self.assertEqual(report.shortfall_units, 2)
        self.assertFalse(report.capacity_sufficient)

    def test_batch_planning_respects_time_limit_and_setup(self):
        report = plan_production_batches(
            total_units=50, maximum_units_per_batch=25, print_hours_per_unit=.5,
            setup_hours_per_batch=1, available_hours_per_batch=11,
        )
        self.assertEqual(report.batch_sizes, (20, 20, 10))
        self.assertEqual(report.batch_count, 3)
        self.assertEqual(report.total_estimated_hours, 28)

    def test_delivery_buffer_uses_nearest_rank_percentile(self):
        report = estimate_delivery_buffer([2, 3, 5, 8], percentile=75)
        self.assertEqual(report.buffered_lead_time_days, 5)
        self.assertAlmostEqual(report.average_lead_time_days, 4.5)
        self.assertEqual(report.recommended_buffer_days, .5)

    def test_supplier_score_combines_on_time_fill_and_quality(self):
        report = analyze_supplier_performance(
            supplier_name="Supplier A", evaluated_orders=10, on_time_orders=8,
            units_ordered=100, units_received=90, accepted_units=81,
        )
        self.assertEqual(report.on_time_delivery_percent, 80)
        self.assertEqual(report.order_fill_percent, 90)
        self.assertEqual(report.accepted_quality_percent, 90)
        self.assertEqual(report.weighted_score_percent, 85)

    def test_priority_ranking_handles_overdue_orders(self):
        report = prioritize_production_orders([
            ProductionOrderPriority("future", 24, 100),
            ProductionOrderPriority("due-now", 0, 20),
            ProductionOrderPriority("late", -12, 10),
        ])
        self.assertEqual(report.orders[0].order_id, "late")
        self.assertEqual(report.orders[0].rank, 1)

    def test_wip_age_flags_watch_and_overdue(self):
        report = analyze_wip_age([
            WIPItem("normal", 2, 4),
            WIPItem("watch", 4, 4),
            WIPItem("late", 9, 4),
        ])
        self.assertEqual(report.watch_count, 1)
        self.assertEqual(report.overdue_count, 1)
        self.assertEqual(report.items[2].status, "overdue")


class TestBusinessDecisionWave(unittest.TestCase):
    def test_cost_sensitivity_rejects_integer_float_overflow(self):
        with self.assertRaises(ValueError):
            analyze_cost_sensitivity(
                base_selling_price=10**1000, base_cost=1,
                price_changes_percent=[0], cost_changes_percent=[0],
            )

    def test_cost_sensitivity_finds_best_profit_case(self):
        report = analyze_cost_sensitivity(
            base_selling_price=100, base_cost=60,
            price_changes_percent=[0, 10], cost_changes_percent=[0, 10],
            variable_fee_percent=2, fixed_fee_per_unit=1,
        )
        self.assertEqual(len(report.scenarios), 4)
        self.assertEqual(report.best_profit_scenario.price_change_percent, 10)
        self.assertAlmostEqual(report.best_profit_scenario.estimated_profit, 46.8)

    def test_cost_of_quality_separates_internal_and_external_failures(self):
        report = calculate_cost_of_quality(
            scrap_units=2, scrap_cost_per_unit=4,
            rework_units=3, rework_cost_per_unit=2,
            internal_failure_labor_hours=1, labor_rate_per_hour=20,
            returned_units=2, cost_per_return=5,
            warranty_claims=1, cost_per_warranty_claim=8,
            inspected_or_produced_units=10,
        )
        self.assertEqual(report.internal_failure_cost, 34)
        self.assertEqual(report.external_failure_cost, 18)
        self.assertEqual(report.total_cost_of_poor_quality, 52)
        self.assertEqual(report.cost_per_unit, 5.2)

    def test_idle_energy_separates_standby_use(self):
        report = calculate_idle_energy(
            idle_power_watts=10, idle_hours=100,
            electricity_price_per_kwh=.3, emission_factor_kg_co2e_per_kwh=.4,
        )
        self.assertEqual(report.energy_kwh, 1)
        self.assertEqual(report.electricity_cost, .3)
        self.assertEqual(report.estimated_emissions_kg_co2e, .4)

    def test_payment_milestones_sum_to_order_total(self):
        report = plan_payment_milestones(
            order_total=1000,
            milestones=[
                PaymentMilestone("Balance", 70, 7),
                PaymentMilestone("Deposit", 30, 0),
            ],
        )
        self.assertEqual(report.scheduled_total, 1000)
        self.assertEqual(report.milestones[0].name, "Deposit")
        self.assertEqual(report.milestones[0].amount_due, 300)

    def test_service_level_reports_lateness(self):
        report = analyze_order_service_level([
            ServiceLevelOrder("A", 2, 1),
            ServiceLevelOrder("B", 3, 5),
        ])
        self.assertEqual(report.on_time_delivery_percent, 50)
        self.assertEqual(report.average_delay_days, 1)
        self.assertEqual(report.maximum_delay_days, 2)

    def test_economic_order_quantity_reports_inventory_tradeoff(self):
        report = calculate_economic_order_quantity(
            annual_demand_units=1000, order_cost=25,
            annual_holding_cost_per_unit=2,
        )
        self.assertAlmostEqual(report.economic_order_quantity, (25000) ** .5)
        self.assertEqual(report.recommended_whole_unit_quantity, 159)
        self.assertAlmostEqual(report.annual_ordering_cost_at_eoq,
                               report.annual_holding_cost_at_eoq)


if __name__ == "__main__":
    unittest.main()
