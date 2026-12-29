import math
import unittest

from hx3d_print_toolkit import (
    ELECTRICITY_DATA_YEAR,
    CountryElectricityRate,
    countries_requiring_manual_electricity_rate,
    get_country_electricity_rate,
    list_country_electricity_rates,
    calculate_print_cost,
)


class TestCountryElectricityCatalogue(unittest.TestCase):
    def test_lists_all_249_iso_entities(self):
        rows = list_country_electricity_rates()
        self.assertEqual(len(rows), 249)
        self.assertEqual(len({row.country_code for row in rows}), 249)
        self.assertTrue(all(isinstance(row, CountryElectricityRate) for row in rows))

    def test_has_141_published_2026_reference_rates(self):
        rows = list_country_electricity_rates()
        known = [row for row in rows if row.price_per_kwh is not None]
        self.assertEqual(len(known), 141)
        self.assertEqual(ELECTRICITY_DATA_YEAR, 2026)

    def test_uae_reference_is_usd_per_kwh_and_marked_household(self):
        row = get_country_electricity_rate("ae")
        self.assertEqual(row.country_name, "United Arab Emirates")
        self.assertAlmostEqual(row.price_per_kwh, 0.08)
        self.assertEqual(row.currency_code, "USD")
        self.assertEqual(row.rate_kind, "household_reference")
        self.assertEqual(row.data_year, 2026)
        self.assertIsNotNone(row.source_url)
        self.assertFalse(row.is_user_override)

    def test_published_rates_include_missing_low_and_high_examples(self):
        self.assertAlmostEqual(get_country_electricity_rate("ET").price_per_kwh, 0.006)
        self.assertAlmostEqual(get_country_electricity_rate("BM").price_per_kwh, 0.464)
        self.assertAlmostEqual(get_country_electricity_rate("LI").price_per_kwh, 0.397)
        self.assertAlmostEqual(get_country_electricity_rate("CV").price_per_kwh, 0.330)

    def test_countries_without_reference_rate_are_present_and_blank(self):
        row = get_country_electricity_rate("AQ")
        self.assertIsNone(row.price_per_kwh)
        self.assertTrue(row.requires_manual_rate)
        self.assertIn(row, countries_requiring_manual_electricity_rate())

    def test_country_reference_can_prefill_print_cost_electricity_input(self):
        rate = get_country_electricity_rate("AE")
        result = calculate_print_cost(
            filament_grams=100,
            filament_price_per_kg=20,
            print_hours=2,
            printer_power_watts=100,
            electricity_price_per_kwh=rate.price_per_kwh,
            currency_code="USD",
        )
        self.assertAlmostEqual(result.energy_kwh, 0.2)
        self.assertAlmostEqual(result.electricity_cost, 0.016)

    def test_manual_override_replaces_reference_and_marks_provenance(self):
        row = get_country_electricity_rate(
            "AE", override_price_per_kwh=0.31, override_currency_code="AED"
        )
        self.assertEqual(row.price_per_kwh, 0.31)
        self.assertEqual(row.currency_code, "AED")
        self.assertEqual(row.rate_kind, "user_entered")
        self.assertIsNone(row.data_year)
        self.assertIsNone(row.source_url)
        self.assertTrue(row.is_user_override)

    def test_manual_override_can_fill_missing_country(self):
        row = get_country_electricity_rate("AQ", override_price_per_kwh=0.22)
        self.assertEqual(row.price_per_kwh, 0.22)
        self.assertFalse(row.requires_manual_rate)
        self.assertTrue(row.is_user_override)

    def test_search_matches_country_name_and_iso_code(self):
        self.assertEqual(list_country_electricity_rates(query="United Arab Emirates")[0].country_code, "AE")
        self.assertEqual(list_country_electricity_rates(query="ae")[0].country_code, "AE")

    def test_limit_and_search_validation(self):
        self.assertEqual(len(list_country_electricity_rates(limit=5)), 5)
        with self.assertRaises(ValueError):
            list_country_electricity_rates(limit=0)

    def test_rejects_unknown_country_code(self):
        with self.assertRaisesRegex(ValueError, "Unknown ISO"):
            get_country_electricity_rate("ZZ")

    def test_rejects_invalid_manual_prices(self):
        for value in (True, -0.01, math.nan, math.inf, -math.inf, "0.2"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    get_country_electricity_rate("AE", override_price_per_kwh=value)

    def test_rejects_huge_manual_price_without_overflowing(self):
        with self.assertRaises(ValueError):
            get_country_electricity_rate("AE", override_price_per_kwh=10 ** 10000)

    def test_rejects_non_string_country_search(self):
        with self.assertRaisesRegex(ValueError, "query must be a string"):
            list_country_electricity_rates(query=None)

    def test_rejects_invalid_override_currency_code(self):
        with self.assertRaisesRegex(ValueError, "three-letter"):
            get_country_electricity_rate(
                "AE", override_price_per_kwh=0.2, override_currency_code="AED1"
            )

    def test_reports_manual_rate_count(self):
        self.assertEqual(len(countries_requiring_manual_electricity_rate()), 108)


if __name__ == "__main__":
    unittest.main()
