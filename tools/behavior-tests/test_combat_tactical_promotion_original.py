"""Asset-free checks for tactical promotion, monolith and withdrawal evidence."""

from collections import Counter
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat_tactical import checkpoints, crt, promotion_original as adapter
from compare import read_json, validate_observations
from economy import blocks, reference_runner
from generate_combat_tactical_promotion import suite
import original
from protocol import ProtocolError, canonical, fingerprint, probe_request


HERE = Path(__file__).resolve().parent


class TacticalPromotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/combat-tactical-promotion.json")
        cls.record = read_json(HERE / "observations/smacx-gog-2.0-combat-tactical-promotion.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_exact_inputs_metadata_and_reference_sources(self):
        generated = suite()
        self.assertEqual(generated, self.suite)
        self.assertEqual(generated, suite())
        rows = self.suite["cases"]
        self.assertEqual(len({canonical(row["input"]) for row in rows}), 1977)
        self.assertEqual(Counter(row["input"]["action"] for row in rows),
                         dict(promote=462, monolith=344, retreat=838, withdrawal=214, stack_order=119))
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "91a3124fd8a5086c8df53c1c85718ebf581e9ab59d29e868c616b2a0444540d3")
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual((ref["contract"], ref["unicorn_version"]), (adapter.ALGORITHM, "2.1.4"))
        for module in (adapter, checkpoints, crt, blocks, original, reference_runner):
            path = Path(module.__file__)
            self.assertEqual(ref["source_sha256"][path.name], hashlib.sha256(path.read_bytes()).hexdigest())
        for row in rows:
            self.assertEqual(row["algorithm"], adapter.ALGORITHM)
            adapter.validate(row["input"])

    def test_promotion_caps_chance_and_home(self):
        out = self.outputs
        self.assertEqual(out["promotion-3-0-0"]["morale"], 4)
        self.assertEqual(out["promotion-3-0-1"]["morale"], 3)
        self.assertEqual(out["promotion-3-0-1"]["seed_after"], 2745024)
        self.assertEqual((out["promotion-6-0-1"]["morale"], out["promotion-6-0-1"]["seed_after"]), (6, 1))
        self.assertEqual(out["home-plain-0-2"]["effective_before"], 1)
        self.assertEqual(out["home-creche-0-2"]["effective_before"], 2)
        for home in ("plain", "creche", "riot_creche"):
            expected = out[f"project-absent-absent-{home}"]
            for nexus in adapter.PROJECTS:
                for cdf in adapter.PROJECTS:
                    self.assertEqual(out[f"project-{nexus}-{cdf}-{home}"], expected)

    def test_monolith_healing_prior_use_and_removal(self):
        out = self.outputs
        first = out["monolith-2-0-9-0-conventional"]
        self.assertEqual((first["damage"], first["morale"], first["movement_spent"], first["state"]), (0, 3, 3, 256))
        self.assertEqual((first["want_before"], first["want_after"]), (1, 0))
        repeated = out["monolith-2-0-9-1-conventional"]
        self.assertEqual((repeated["damage"], repeated["morale"], repeated["want_before"]), (0, 2, 0))
        removed = out["late-visited-8"]
        self.assertEqual(removed["owner_view_items"], removed["tile_items"])
        self.assertEqual(removed["tile_items"] & 0x2000, 0)
        self.assertEqual(first["tile_items"] & 0x2000, 0x2000)

    def test_disengagement_filters(self):
        out = self.outputs
        base = out["speed-infantry-speeder-1-0"]
        self.assertEqual(base, dict(attacker_speed=3, defender_speed=6, withdrawal_damage_countdown=5))
        self.assertEqual(out["screen-1-1-1-open-0"], base)
        for case in ("screen-1-0-1-open-0", "screen-1-1-2-open-0", "screen-0-0-1-open-1",
                     "screen-0-0-1-base-0", "screen-0-0-1-bunker-0", "screen-0-0-1-airbase-0"):
            self.assertEqual(out[case]["withdrawal_damage_countdown"], 0)

    def test_round_sequences_and_vehicle_relocation(self):
        out = self.outputs
        open_board = out["escape-water-0-0"]
        self.assertEqual(open_board["rounds"], [[0, 1], [0, 2], [0, 3], [1, 3], [1, 4], [1, 5]])
        self.assertEqual(open_board["occupied_tiles"], [[2, 4, 1], [6, 4, 2]])
        self.assertEqual(out["escape-water-2-0"]["units"][1]["position"], [5, 3])
        self.assertEqual(out["escape-water-3-0"]["units"][1]["position"], [5, 5])
        self.assertEqual(out["escape-water-7-0"]["checkpoint"], "zero_hit_points")
        wounded = out["escape-rounds-hovertank-6-12-2-0"]
        self.assertEqual((wounded["initial_countdown"], wounded["rounds"]), (2, [[0, 7], [0, 8]]))
        for row in self.suite["cases"]:
            values = row["input"]
            if values["action"] != "withdrawal":
                continue
            result = out[row["id"]]
            prior = [0, values["damage"]]
            for hit in result["rounds"]:
                self.assertIn(tuple(a - b for a, b in zip(hit, prior)), ((1, 0), (0, 1)))
                prior = hit
            self.assertEqual(prior, [u["damage"] for u in result["units"]])
            self.assertEqual(result["defender_moved"], int(result["checkpoint"] == "after_relocation"))
            for owner, unit in enumerate(result["units"], 1):
                self.assertIn(unit["position"] + [owner], result["occupied_tiles"])
                self.assertEqual(unit["links"], [-1, -1])

    def test_whole_stack_relinks_with_stable_morale(self):
        for row in self.suite["cases"]:
            values = row["input"]
            if values["action"] != "stack_order":
                continue
            units = self.outputs[row["id"]]["units"]
            head = values["selected"]
            expected = [head] + [slot for slot in values["order"] if slot != head]
            for i, slot in enumerate(expected):
                next_id = expected[i + 1] if i + 1 < len(expected) else -1
                prev_id = expected[i - 1] if i else -1
                self.assertEqual(units[slot], dict(position=[0, 0], morale=slot, links=[next_id, prev_id]))

    def test_rejects_malformed_inputs(self):
        samples = {row["input"]["action"]: row["input"] for row in self.suite["cases"]}
        for action, patch in (("promote", {"seed": -1}), ("promote", {"armor": True}),
                              ("promote", {"command_nexus": []}), ("promote", {"home": "missing"}),
                              ("monolith", {"morale": 7}), ("monolith", {"already_upgraded": 1}),
                              ("retreat", {"reactor": 1, "damage": 10}), ("retreat", {"hold": 0}),
                              ("retreat", {"stack_size": 0}), ("withdrawal", {"blocked": 8}),
                              ("withdrawal", {"offense_strength": 0}), ("stack_order", {"order": [0, 0]}),
                              ("stack_order", {"selected": -1}), ("stack_order", {"other": 1})):
            with self.subTest(action=action, patch=patch), self.assertRaises(ProtocolError):
                adapter.validate(samples[action] | patch)
        for seed in (-1, True, 2**32):
            with self.assertRaises(ValueError):
                crt.fixture(seed)

    def test_wrong_digest_precedes_optional_dependencies(self):
        request = canonical(probe_request({"version": 1, "cases": self.suite["cases"][:1]}))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "terranx.exe"
            with path.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            result = subprocess.run([sys.executable, "-S", "-m", "combat_tactical.promotion_original",
                                     "--exe", str(path)], cwd=HERE, input=request,
                                    text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256", result.stderr)


if __name__ == "__main__":
    unittest.main()
