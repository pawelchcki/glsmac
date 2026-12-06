"""Asset-free checks for Classic resource and terraforming observations."""

from collections import Counter
import itertools
from pathlib import Path
import unittest

from classic_smac import tiles
from classic_smac.runtime import EXECUTABLE_SHA256
from compare import read_json, validate_observations
from economy import worker_resources_contract as land_worker
from generate_classic_smac_tiles import suite
from protocol import ProtocolError, canonical, probe_request


class ClassicTileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).parent
        cls.suite = read_json(cls.root / "cases/classic-smac-tiles.json")
        cls.record = read_json(cls.root / "observations/smac-gog-classic-tiles.json")
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.cases = probe_request(cls.suite)["cases"]

    def test_generator_and_recording(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(self.record["repeat"], 2)
        metadata = self.record["reference"]
        self.assertEqual(metadata["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((metadata["engine"], metadata["engine_version"]), ("unicorn", "2.1.4"))
        counts = Counter(case["algorithm"] for case in self.cases)
        self.assertEqual(counts, {tiles.BASE: 504, land_worker.ALGORITHM: 576, tiles.WORKER: 743, tiles.FORMER: 568})
        for case in self.cases:
            tiles.validate(case["algorithm"], case["input"])
        signatures = {(c["algorithm"], canonical(c["input"])) for c in self.cases}
        self.assertEqual(len(signatures), len(self.cases))

    def test_shared_food_mineral_energy_outputs(self):
        indexed = {case["id"]: case for case in self.cases}
        for topic in ("base-square-resources", "land-worker-resources"):
            source = self.root / "economy"
            other_suite = read_json(source / "cases" / (topic + ".json"))
            other_record = read_json(source / "observations" / f"smacx-gog-2.0-{topic}.json")
            other = validate_observations(other_record, other_suite)
            for case in probe_request(other_suite)["cases"]:
                key = case["id"]
                self.assertEqual(case, indexed[key])
                self.assertEqual(canonical(other[key]), canonical(self.outputs[key]), key)

    def test_worker_surface_coverage_and_scratch_witnesses(self):
        worker = [c["input"] for c in self.cases if c["algorithm"] == tiles.WORKER]
        self.assertEqual({d["surface"] for d in worker if d["altitude"] < 3}, set(tiles.SEA))
        self.assertEqual({d["surface"] for d in worker if d["altitude"] >= 3}, set(tiles.LAND))
        self.assertEqual({(d["rainfall"], d["rockiness"]) for d in worker},
                         set(itertools.product(range(3), repeat=2)))
        self.assertEqual(self.outputs["worker-borehole-0465"], {
            "bonus_type": 2, "base_energy_cache": 0,
            "reduction": {"NUTRIENTS": 0, "MINERALS": 0, "ENERGY": 4},
            "yields": {"NUTRIENTS": 0, "MINERALS": 8, "ENERGY": 2}})
        self.assertEqual(self.outputs["worker-fungus-0670"]["yields"], {"NUTRIENTS": 1, "MINERALS": 0, "ENERGY": 0})
        self.assertEqual(self.outputs["worker-fungus-0696"]["yields"], {"NUTRIENTS": 1, "MINERALS": 2, "ENERGY": 3})

    def test_former_fixture_uses_classic_terraforming_component(self):
        # The stock Terraforming Unit occupies slot 15 in Classic and 18 in SMAX.
        data = next(c["input"] for c in self.cases if c["algorithm"] == tiles.FORMER)
        fixture = dict(tiles.former_fixture(data, bytes(tiles.SWITCH_TABLE - tiles.IMAGE_BASE + 32)))
        self.assertEqual(fixture[0x9B020C + 52][1], 15)
        self.assertEqual(fixture[0x9B6FB0 + 16 * 15], bytes((0, 0, 9)))

    def test_former_actions_projects_and_progress(self):
        unmodified = {(c["input"]["action"], c["input"]["altitude"], c["input"]["super_former"],
                       c["input"]["weather_paradigm"], c["input"]["moves_spent"])
                      for c in self.cases if c["algorithm"] == tiles.FORMER and c["input"]["rule_turns"] == 4
                      and not c["input"]["work_done"] and not c["input"]["items"] and not c["input"]["rockiness"]}
        self.assertEqual(unmodified, set(itertools.product(range(19), (2, 3), (False, True), (False, True), (0, 3))))
        self.assertEqual(self.outputs["former-00-0000"], {"remaining_turns": 3, "contribution_points": 2})
        self.assertEqual(self.outputs["former-10-0545"], {"remaining_turns": 5, "contribution_points": 4})
        self.assertEqual(self.outputs["former-17-0529"], {"remaining_turns": 32, "contribution_points": 2})

    def test_reject_out_of_contract_fixtures(self):
        by_algorithm = {case["algorithm"]: case["input"] for case in self.cases}
        changes = [
            (tiles.FORMER, {"action": True}), (tiles.FORMER, {"action": 19}),
            (tiles.FORMER, {"work_done": 256}), (tiles.FORMER, {"rule_turns": 0}),
            (tiles.FORMER, {"items": ["road", "road"]}), (tiles.FORMER, {"fungicidal": 1}),
            (tiles.WORKER, {"altitude": 1, "surface": "forest"}), (tiles.WORKER, {"altitude": 1, "river": True}),
            (tiles.WORKER, {"bonus": []}), (tiles.WORKER, {"fungus_potential": [1, False, 3]}),
            (tiles.WORKER, {"extra": 0}), (tiles.BASE, {"faction_id": 0}),
            (land_worker.ALGORITHM, {"profile": "missing"}),
        ]
        for algorithm, delta in changes:
            with self.subTest(algorithm=algorithm, change=delta), self.assertRaises(ProtocolError):
                tiles.validate(algorithm, by_algorithm[algorithm] | delta)


if __name__ == "__main__":
    unittest.main()
