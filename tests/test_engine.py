import math
import unittest

from app.eval.runner import run
from app.orchestrator.planner import plan
from app.schemas import PlanRequest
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


if __name__ == "__main__":
    unittest.main()
