import unittest

from hx3d_print_toolkit import (
    PrintOrderItem, amortize_sample_cost, calculate_print_order,
)


class TestPrintOrder(unittest.TestCase):
    def test_multi_product_order_with_reprints_samples_and_fees(self):
        report = calculate_print_order(
            [
                PrintOrderItem("Desk stand", 10, 5, 15, failure_rate_percent=10, sample_cost=20),
                PrintOrderItem("Cable clip", 2, 20, 40),
            ],
            packaging_cost=5, shipping_cost=7, labor_overhead=4, other_costs=2,
            discount_percent=10, fixed_discount=3,
            payment_fee_percent=2, tax_percent=5, currency_code="AED", language="ar",
        )
        self.assertEqual(report.quantity, 12)
        self.assertAlmostEqual(report.gross_revenue, 230)
        self.assertAlmostEqual(report.discount_amount, 26)
        self.assertAlmostEqual(report.net_revenue, 204)
        self.assertAlmostEqual(report.production_cost, 90)
        self.assertAlmostEqual(report.reprint_reserve_cost, 5.5555555556)
        self.assertAlmostEqual(report.sample_cost, 20)
        self.assertAlmostEqual(report.payment_fee, 4.08)
        self.assertAlmostEqual(report.tax_amount, 10.2)
        self.assertAlmostEqual(report.customer_total, 214.2)
        self.assertAlmostEqual(report.profit, 66.3644444444)
        self.assertEqual(report.currency_code, "AED")
        self.assertEqual(report.language, "ar")
        self.assertEqual(len(report.to_dict()["items"]), 2)

    def test_discount_cannot_exceed_order_revenue(self):
        with self.assertRaises(ValueError):
            calculate_print_order(
                [PrintOrderItem("Part", 1, 1, 10)], fixed_discount=11,
            )

    def test_failure_rate_must_be_below_one_hundred_percent(self):
        with self.assertRaises(ValueError):
            calculate_print_order(
                [PrintOrderItem("Part", 1, 1, 10, failure_rate_percent=100)],
            )

    def test_sample_cost_is_amortized_over_expected_sales(self):
        result = amortize_sample_cost(
            sample_cost=60, expected_sales_units=20, allocated_sales_units=5,
        )
        self.assertEqual(result.sample_cost_per_unit, 3)
        self.assertEqual(result.allocated_sample_cost, 15)
        self.assertEqual(result.unallocated_sample_cost, 45)

    def test_rejects_invalid_sample_allocation(self):
        with self.assertRaises(ValueError):
            amortize_sample_cost(sample_cost=10, expected_sales_units=5, allocated_sales_units=6)


    def test_formats_order_report_in_arabic(self):
        from hx3d_print_toolkit import format_print_order_report
        report = calculate_print_order(
            [PrintOrderItem("Stand", 2, 5, 12)],
            currency_code="AED", language="ar",
        )
        formatted = format_print_order_report(report)
        self.assertEqual(formatted["title"], "ملخص طلب الطباعة ثلاثية الأبعاد")
        self.assertIn("الربح التقديري", formatted)
        self.assertIn("المنتج", formatted["items"][0])
        self.assertIn("AED", formatted["الإجمالي على العميل"])


if __name__ == "__main__":
    unittest.main()
