"""Tests unitarios de normalización, centinelas, QC, agregación y UPSERT."""
from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

from src.storage.db import MarsWeatherDB
from src.transform.normalizer import (
    HourlyAccumulator,
    WeatherReading,
    clean_sensor,
    km_to_c,
    normalize_row,
    parse_lmst,
)


class CleanSensorTests(unittest.TestCase):
    def test_accepts_value_inside_range(self):
        self.assertEqual(clean_sensor(-25.4, -130.0, 40.0), -25.4)
        self.assertEqual(clean_sensor(0.0, 0.0, 60.0), 0.0)
        self.assertEqual(clean_sensor(360.0, 0.0, 360.0), 360.0)

    def test_rejects_out_of_range(self):
        self.assertIsNone(clean_sensor(-200.0, -130.0, 40.0))
        self.assertIsNone(clean_sensor(41.0, -130.0, 40.0))
        self.assertIsNone(clean_sensor(60.1, 0.0, 60.0))

    def test_rejects_sentinels(self):
        self.assertIsNone(clean_sensor(-999.0, -1e9, 1e9))
        self.assertIsNone(clean_sensor(999999999.0, -1e12, 1e12))
        self.assertIsNone(clean_sensor(-9999.0, -1e9, 1e9))

    def test_rejects_none_nan_and_text(self):
        self.assertIsNone(clean_sensor(None, 0.0, 1.0))
        self.assertIsNone(clean_sensor(float("nan"), 0.0, 1.0))
        self.assertIsNone(clean_sensor(float("inf"), 0.0, 1.0))
        self.assertIsNone(clean_sensor("n/d", 0.0, 1.0))

    def test_kelvin_conversion(self):
        self.assertAlmostEqual(km_to_c(273.15), 0.0)
        self.assertAlmostEqual(km_to_c(210.11), -63.04)
        self.assertIsNone(km_to_c(None))


class ParseLmstTests(unittest.TestCase):
    def test_meda_format(self):
        self.assertEqual(parse_lmst("01860M00:00:00.771"), (1860, 0))
        self.assertEqual(parse_lmst("01979M23:59:59.000"), (1979, 23))

    def test_small_sol_formats(self):
        self.assertEqual(parse_lmst("00001M13:13:15.824"), (1, 13))
        self.assertEqual(parse_lmst("00939M11:39:19.010"), (939, 11))

    def test_invalid(self):
        self.assertIsNone(parse_lmst(""))
        self.assertIsNone(parse_lmst("sin-hora"))
        self.assertIsNone(parse_lmst("01860M24:00:00.000"))


class NormalizeRowTests(unittest.TestCase):
    def _base(self, **overrides):
        row = {
            "mission_id": "M2020",
            "instrument_id": "MEDA",
            "sol": "1200",
            "lmst": "12:00",
            "temp_c": -25.4,
            "pressure_pa": 725.0,
            "wind_speed_mps": 6.2,
            "wind_dir_deg": 210.0,
        }
        row.update(overrides)
        return row

    def test_ok_reading(self):
        reading = normalize_row(self._base(), "sample_meda.csv")
        self.assertIsInstance(reading, WeatherReading)
        self.assertEqual(reading.qc_flag, "OK")
        self.assertEqual(reading.sol, 1200)
        self.assertEqual(reading.temp_c, -25.4)
        self.assertEqual(reading.wind_dir_deg, 210.0)
        self.assertEqual(reading.source_file, "sample_meda.csv")

    def test_degraded_when_wind_missing(self):
        reading = normalize_row(self._base(wind_speed_mps=None, wind_dir_deg=""), "sample.csv")
        self.assertEqual(reading.qc_flag, "DEGRADED")
        self.assertIsNone(reading.wind_speed_mps)
        self.assertIsNone(reading.wind_dir_deg)
        self.assertIsNotNone(reading.temp_c)
        self.assertIsNotNone(reading.pressure_pa)

    def test_missing_when_pressure_is_sentinel(self):
        reading = normalize_row(self._base(pressure_pa=-999.0), "sample.csv")
        self.assertEqual(reading.qc_flag, "MISSING")
        self.assertIsNone(reading.pressure_pa)

    def test_out_of_range_values_become_none(self):
        reading = normalize_row(self._base(temp_c=-200.0, wind_speed_mps=99.0, wind_dir_deg=-1.0), "x.csv")
        self.assertEqual(reading.qc_flag, "MISSING")
        self.assertIsNone(reading.temp_c)
        self.assertIsNone(reading.wind_speed_mps)
        self.assertIsNone(reading.wind_dir_deg)

    def test_wind_direction_360_is_normalized(self):
        reading = normalize_row(self._base(wind_dir_deg=360.0), "x.csv")
        self.assertEqual(reading.wind_dir_deg, 0.0)
        self.assertEqual(reading.qc_flag, "OK")

    def test_wind_speed_zero_is_valid(self):
        reading = normalize_row(self._base(wind_speed_mps=0.0, wind_dir_deg=0.0), "x.csv")
        self.assertEqual(reading.qc_flag, "OK")
        self.assertEqual(reading.wind_speed_mps, 0.0)


class HourlyAccumulatorTests(unittest.TestCase):
    def test_means_and_circular_direction(self):
        acc = HourlyAccumulator()
        acc.add(100, 12, "a.csv", temp_c=-60.0, pressure_pa=700.0, wind_speed_mps=4.0, wind_dir_deg=350.0)
        acc.add(100, 12, "a.csv", temp_c=-64.0, pressure_pa=702.0, wind_speed_mps=6.0, wind_dir_deg=10.0)
        acc.add(100, 13, "b.csv", temp_c=-70.0)
        rows = acc.rows("M2020", "MEDA")

        self.assertEqual(len(rows), 2)
        noon = rows[0]
        self.assertEqual(noon["lmst"], "12:00")
        self.assertAlmostEqual(noon["temp_c"], -62.0)
        self.assertAlmostEqual(noon["pressure_pa"], 701.0)
        self.assertAlmostEqual(noon["wind_speed_mps"], 5.0)
        # 350° y 10° tienen su vector medio en 0° (no en 180°)
        self.assertTrue(math.isclose(noon["wind_dir_deg"], 0.0, abs_tol=1e-6))
        self.assertEqual(noon["source_file"], "a.csv")

        afternoon = rows[1]
        self.assertEqual(afternoon["lmst"], "13:00")
        self.assertIsNone(afternoon["pressure_pa"])
        self.assertIsNone(afternoon["wind_dir_deg"])

    def test_hour_bounds(self):
        acc = HourlyAccumulator()
        acc.add(1, 24, "a.csv", temp_c=1.0)
        acc.add(1, -1, "a.csv", temp_c=1.0)
        self.assertEqual(len(acc), 0)


class DatabaseUpsertTests(unittest.TestCase):
    def test_upsert_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = MarsWeatherDB(Path(tmp) / "test.sqlite")
            try:
                reading = normalize_row(
                    {
                        "mission_id": "MSL",
                        "instrument_id": "REMS",
                        "sol": 4967,
                        "lmst": "14:00",
                        "temp_c": -31.0,
                        "pressure_pa": 706.2,
                        "wind_speed_mps": 5.8,
                        "wind_dir_deg": 274.3,
                    },
                    "rems.tab",
                )
                self.assertEqual(db.upsert_readings([reading]), 1)
                self.assertEqual(db.upsert_readings([reading]), 1)
                rows = db.fetch_by_sol("MSL", 4960, 4970)
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["qc_flag"], "OK")

                updated = normalize_row(
                    {
                        "mission_id": "MSL",
                        "instrument_id": "REMS",
                        "sol": 4967,
                        "lmst": "14:00",
                        "temp_c": -30.0,
                        "pressure_pa": 706.5,
                        "wind_speed_mps": 5.8,
                        "wind_dir_deg": 274.3,
                    },
                    "rems.tab",
                )
                db.upsert_readings([updated])
                rows = db.fetch_by_sol("MSL", 4960, 4970)
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["temp_c"], -30.0)
                self.assertEqual(rows[0]["pressure_pa"], 706.5)
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
