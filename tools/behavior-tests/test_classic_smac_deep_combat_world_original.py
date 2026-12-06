"""Asset-free integrity, coverage and observable-state checks for Classic combat/world."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from classic_smac.runtime import ClassicOracle, EXECUTABLE_SHA256, EXECUTABLE_SIZE
from classic_smac_deep import combat_world as adapter
from compare import read_json, validate_observations
from generate_classic_smac_deep_combat_world import ROOT, suite
from original import ProbeError
from protocol import ProtocolError, fingerprint


class CombatWorldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-deep-combat-world.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-deep-combat-world.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def inputs(self, algorithm):
        return [r for r in self.suite["cases"] if r["algorithm"] == algorithm]

    def test_repeat_record_and_generation(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual((ref["executable_sha256"], ref["engine"], ref["engine_version"]),
                         (EXECUTABLE_SHA256, "unicorn", "2.1.4"))
        self.assertEqual(fingerprint(self.record["observations"]),
                         "c1c8a254a41983a35131bfe22140341c292f8186363e235d009d15d951dbae0b")
        rows = self.suite["cases"]
        self.assertEqual(Counter(r["algorithm"] for r in rows), {
            adapter.ARTILLERY: 654, adapter.INTERCEPT: 1215, adapter.movement.ALGORITHM: 1599,
            adapter.PROTOTYPE: 715, adapter.UPGRADE: 761,
        })
        self.assertEqual(len({(r["algorithm"], fingerprint(r["input"])) for r in rows}), len(rows))
        for row in rows:
            adapter.validate(row["algorithm"], row["input"])
        for algorithm, functions in adapter.FUNCTIONS.items():
            self.assertEqual([(r["function"], int(r["address"], 16), int(r["end"], 16))
                              for r in ref["functions"] if r["algorithm"] == algorithm], list(functions))

    def test_artillery_modifier_order_morale_and_terrain(self):
        rows = self.inputs(adapter.ARTILLERY)
        self.assertEqual(Counter(r["input"]["mode"] for r in rows), {"duel": 354, "bombardment": 300})
        self.assertEqual({(r["input"]["attacker"]["altitude"], r["input"]["defender"]["altitude"])
                          for r in rows if r["input"]["mode"] == "duel"},
                         {(a, d) for a in range(8) for d in range(8)})
        self.assertEqual(self.outputs["bombard-alt-5-3-b1-near"], {
            "strengths": [1728, 1080], "morale": [3, 3], "terrain_label": "rocky",
            "modifiers": {"attacker": [{"label": "altitude", "percent": 50}],
                          "defender": [{"label": "bunker", "percent": 50}, {"label": "sensor", "percent": 25}]},
        })
        self.assertEqual(self.outputs["bombard-alt-5-3-b1-distant"]["strengths"], [1728, 864])
        for r in rows:
            self.assertEqual(set(self.outputs[r["id"]]), {"strengths", "morale", "terrain_label", "modifiers"})

    def test_interception_return_and_roster_links(self):
        rows = self.inputs(adapter.INTERCEPT)
        self.assertEqual(Counter(self.outputs[r["id"]]["dispatched"] for r in rows), {0: 486, 1: 729})
        for row in rows:
            inputs, output = row["input"], self.outputs[row["id"]]
            self.assertEqual(len(inputs["units"]), len(output["units"]))
            for slot, unit in enumerate(output["units"]):
                self.assertEqual(unit["damage"], inputs["units"][slot]["damage"])
                for key, inverse in (("next", "previous"), ("previous", "next")):
                    link = unit[key]
                    if link != -1:
                        self.assertIn(link, range(len(output["units"])))
                        other = output["units"][link]
                        self.assertEqual((other[inverse], other["position"]), (slot, unit["position"]))
            for tile in output["tiles"]:
                self.assertEqual(bool(tile["items"] & 2),
                                 any(u["position"] == tile["position"] for u in output["units"]))
        self.assertEqual(self.outputs["reach-0-base-0-14-4"]["dispatched"], 1)
        self.assertEqual(self.outputs["reach-1-base-0-14-4"]["dispatched"], 0)
        self.assertEqual(self.outputs["choice-00-00"]["lift"]["position"], [10, 4])
        self.assertEqual(self.outputs["choice-27-00"]["lift"]["position"], [6, 4])

    def test_movement_chassis_infrastructure_and_fungus(self):
        rows = self.inputs(adapter.movement.ALGORITHM)
        for key, domain in (("chassis", range(9)), ("step", adapter.movement.STEPS),
                            ("faction", range(8)), ("toggle", (False, True))):
            self.assertEqual({r["input"][key] for r in rows}, set(domain))
        for case_id, cost in (("network-0161", 0), ("network-0081", 1), ("network-0403", 3),
                              ("fungus-1080", 9), ("fungus-1137", 12)):
            self.assertEqual(self.outputs[case_id], {"movement_subunits": cost})

    def test_ability_and_upgrade_quotes(self):
        rows = self.inputs(adapter.PROTOTYPE)
        self.assertEqual({a["slot"] for r in rows for a in r["input"]["abilities"]}, set(range(24)))
        grid = [r["input"] for r in rows if r["id"].startswith("classic-slot23-single-code")]
        self.assertEqual(len(grid), 384)
        self.assertEqual({(d["abilities"][0]["cost_code"], d["abilities"][0]["land_surcharge"],
                           d["components"]["reactor"], d["components"]["triad"]) for d in grid},
                         {(c, land, reactor, triad) for c in range(-7, 9) for land in (False, True)
                          for reactor in range(1, 5) for triad in range(3)})
        for case_id, cost in (("single-code0-triad0-r1-land0", 14), ("single-code0-triad0-r1-land1", 18),
                              ("paired-codes0-8", 42), ("paired-codes8-0", 46)):
            self.assertEqual(self.outputs["classic-slot23-" + case_id], {"rows": cost})
        self.assertEqual(self.outputs["quote-slot64-rows7-built0-absent"], {"energy_credits": 1320})
        self.assertEqual(self.outputs["quote-slot64-rows7-built1-owned"], {"energy_credits": 30})

    def test_reject_invalid_fixture_and_binary(self):
        for algorithm, path, value in ((adapter.ARTILLERY, ("bunker",), 1),
                                       (adapter.INTERCEPT, ("target",), [16, 0]),
                                       (adapter.movement.ALGORITHM, ("road_rate",), 0),
                                       (adapter.PROTOTYPE, ("abilities", 0, "slot"), 24),
                                       (adapter.PROTOTYPE, ("components", "weapon_id"), 21),
                                       (adapter.UPGRADE, ("target", "stored_rows"), 256)):
            data = deepcopy(self.inputs(algorithm)[0]["input"])
            item = data
            for key in path[:-1]:
                item = item[key]
            item[path[-1]] = value
            with self.subTest(path=path, value=value), self.assertRaises(ProtocolError):
                adapter.validate(algorithm, data)
        with tempfile.TemporaryDirectory() as directory:
            wrong = Path(directory) / "terran.exe"
            wrong.write_bytes(bytes(EXECUTABLE_SIZE))
            with patch.dict("sys.modules", {"pefile": None, "unicorn": None}):
                with self.assertRaisesRegex(ProbeError, "fingerprint"):
                    ClassicOracle(wrong)


if __name__ == "__main__":
    unittest.main()
