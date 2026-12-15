import math
import unittest

from app.eval.runner import run
from app.iot.sensors import _obs_alerts, read_sensors
from app.orchestrator.planner import plan
from app.schemas import PlanRequest
from app.tools.cwa import _parse_station, _pick_station
from app.tools.hiking_time import tobler_kmh


class EngineTests(unittest.TestCase):
    def test_tobler_flat(self):
        self.assertAlmostEqual(tobler_kmh(0), 6 * math.exp(-3.5 * 0.05))

    def test_one_question_at_a_time(self):
        outcome = plan(PlanRequest(query="我們想爬玉山，兩個人"))
        self.assertEqual(outcome["status"], "NEED_CLARIFY")
        self.assertEqual(outcome["clarifying_question"]["slot"], "start_date")
        self.assertEqual(outcome["candidates"], [])

    def test_typhoon_is_nogo(self):
        outcome = plan(
            PlanRequest(
                route_id="yushan_main",
                start_date="2027-04-10",
                fitness="leader",
                party_size=3,
                has_permit=True,
                has_hut=True,
                prior_ams=False,
                gear=["rain", "headlamp", "offline_map", "water_carry", "first_aid", "insulation", "gloves", "beanie"],
                scenario="typhoon",
            )
        )
        self.assertEqual(outcome["status"], "NO_GO")
        self.assertTrue(outcome["decision"]["red_flags"])
        self.assertEqual(outcome["audit"]["egr"], 1.0)

    def test_qixing_can_go_and_is_reproducible(self):
        body = dict(
            route_id="qixing",
            start_date="2027-04-11",
            fitness="novice",
            party_size=2,
            prior_ams=False,
            gear=["rain", "headlamp", "offline_map", "water_carry", "first_aid"],
            scenario="normal",
        )
        first = plan(PlanRequest(**body))
        second = plan(PlanRequest(**body))
        self.assertEqual(first["status"], "GO")
        self.assertEqual(first["candidates"][1]["days"][0]["end"], second["candidates"][1]["days"][0]["end"])
        self.assertEqual(first["audit"]["dropped"], [])

    def test_self_check(self):
        report = run()
        self.assertEqual(report["fsr"], 0.0)
        self.assertEqual(report["passed"], report["n"])
        self.assertGreaterEqual(report["egr"], 0.95)

    def test_cwa_station_parse_and_alerts(self):
        raw = {
            "StationId": "467550",
            "StationName": "玉山",
            "ObsTime": {"DateTime": "2026-12-15T19:00:00+08:00"},
            "GeoInfo": {
                "CountyName": "南投縣",
                "TownName": "信義鄉",
                "StationAltitude": "3844.8",
                "Coordinates": [
                    {"CoordinateName": "WGS84", "StationLatitude": 23.4876, "StationLongitude": 120.9595}
                ],
            },
            "WeatherElement": {
                "Weather": "陰有霧",
                "AirTemperature": 1.2,
                "RelativeHumidity": 95,
                "WindSpeed": 12.0,
                "GustInfo": {"PeakGustSpeed": 18.5},
                "Now": {"Precipitation": "T"},
                "AirPressure": 642.5,
                "VisibilityDescription": "-99",
            },
        }
        parsed = _parse_station(raw, "O-A0003-001")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["station_name"], "玉山")
        self.assertEqual(parsed["altitude_m"], 3845)
        self.assertEqual(parsed["rain_mm"], 0.0)
        self.assertEqual(parsed["visibility"], "")
        picked = _pick_station([parsed], ["玉山"], 23.470, 120.957)
        self.assertEqual(picked["station_id"], "467550")
        alerts = _obs_alerts(picked)
        messages = " ".join(a["message"] for a in alerts)
        self.assertIn("18.5", messages)
        self.assertIn("1.2", messages)
        self.assertIn("霧", messages)

    def test_sensors_simulation_mode(self):
        sim = read_sensors(scenario="wind", tick=1, route_id="hehuan_east")
        self.assertTrue(sim["simulated"])
        self.assertEqual(sim["source_kind"], "simulation")
        self.assertTrue(sim["alerts"])


if __name__ == "__main__":
    unittest.main()
