import math
import unittest
from datetime import datetime, timedelta, timezone

from hx3d_print_toolkit import (
    EnergyMeterReading,
    EnergyMeterReport,
    compare_energy_meter_readings,
)


class TestEnergyMeter(unittest.TestCase):
    def setUp(self):
        self.start_time = datetime(2026, 12, 30, 8, tzinfo=timezone.utc)

    def reading(self, value, hours=0, source="metered"):
        return EnergyMeterReading(value, self.start_time + timedelta(hours=hours), source)

    def test_measures_energy_and_average_power(self):
        result = compare_energy_meter_readings(self.reading(1000), self.reading(1750, 5))
        self.assertIsInstance(result, EnergyMeterReport)
        self.assertEqual(result.energy_wh, 750)
        self.assertEqual(result.energy_kwh, 0.75)
        self.assertEqual(result.duration_hours, 5)
        self.assertEqual(result.average_power_watts, 150)
        self.assertEqual(result.reading_quality, "metered")
        self.assertFalse(result.counter_wrapped)

    def test_calculates_baseline_variance(self):
        result = compare_energy_meter_readings(
            self.reading(200), self.reading(800, 2), baseline_kwh=0.5
        )
        self.assertAlmostEqual(result.baseline_variance_kwh, 0.1)
        self.assertAlmostEqual(result.baseline_variance_percent, 20)

    def test_zero_baseline_has_no_percentage(self):
        result = compare_energy_meter_readings(
            self.reading(0), self.reading(100, 1), baseline_kwh=0
        )
        self.assertEqual(result.baseline_variance_kwh, 0.1)
        self.assertIsNone(result.baseline_variance_percent)

    def test_known_counter_rollover(self):
        result = compare_energy_meter_readings(
            self.reading(9900), self.reading(100, 1), counter_rollover_wh=10000
        )
        self.assertEqual(result.energy_wh, 200)
        self.assertTrue(result.counter_wrapped)

    def test_counter_reset_is_not_guessed_as_rollover(self):
        with self.assertRaisesRegex(ValueError, "counter decreased"):
            compare_energy_meter_readings(self.reading(900), self.reading(20, 1))

    def test_rejects_readings_at_or_above_rollover(self):
        with self.assertRaisesRegex(ValueError, "below the counter"):
            compare_energy_meter_readings(
                self.reading(10000), self.reading(20, 1), counter_rollover_wh=10000
            )

    def test_mixed_sources_are_labelled(self):
        result = compare_energy_meter_readings(
            self.reading(10, source="metered"),
            self.reading(110, 1, source="device_reported"),
        )
        self.assertEqual(result.reading_quality, "mixed_sources")

    def test_rejects_naive_datetime(self):
        with self.assertRaisesRegex(ValueError, "timezone"):
            EnergyMeterReading(10, datetime(2026, 12, 30))

    def test_rejects_bad_values_and_source(self):
        for value in (True, -1, math.nan, math.inf, "10"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                EnergyMeterReading(value, self.start_time)
        with self.assertRaisesRegex(ValueError, "source"):
            EnergyMeterReading(10, self.start_time, "guess")

    def test_rejects_non_increasing_timestamps(self):
        with self.assertRaisesRegex(ValueError, "later than"):
            compare_energy_meter_readings(self.reading(10, 1), self.reading(20, 1))

    def test_rejects_invalid_baseline_and_rollover(self):
        for value in (-1, math.nan, math.inf, True):
            with self.subTest(baseline=value), self.assertRaises(ValueError):
                compare_energy_meter_readings(
                    self.reading(0), self.reading(100, 1), baseline_kwh=value
                )
        with self.assertRaises(ValueError):
            compare_energy_meter_readings(
                self.reading(900), self.reading(20, 1), counter_rollover_wh=math.nan
            )

    def test_missing_measurements_are_not_zero(self):
        with self.assertRaises(ValueError):
            compare_energy_meter_readings(None, self.reading(100, 1))


if __name__ == "__main__":
    unittest.main()
