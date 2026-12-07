import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat.combat_artillery_original import ALGORITHM, FUNCTIONS, validate_case
from compare import read_json, validate_observations
from generate_combat_artillery import suite
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, canonical, fingerprint, probe_request


DIRECTORY = Path(__file__).resolve().parent


class ArtilleryReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(DIRECTORY / "cases/combat-artillery.json")
        cls.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-combat-artillery.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generator_and_record_fingerprints(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(suite(), self.suite)
        self.assertEqual(len(self.outputs), 654)
        self.assertEqual(len({canonical(c["input"]) for c in self.suite["cases"]}), 654)
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], ALGORITHM)
        self.assertEqual((ref["engine"], ref["engine_version"]), ("unicorn", "2.1.4"))
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual([f["name"] for f in ref["functions"]], [f[0] for f in FUNCTIONS])
        self.assertEqual(fingerprint(self.record["observations"]),
                         "216008f15608898aa024bf65c65221d3e245e6b59ef25d62e80fe9e2eaa3dc41")

    def test_outputs_and_mode_coverage(self):
        duel_levels = set()
        for case in self.suite["cases"]:
            values = validate_case(case)
            out = self.outputs[case["id"]]
            self.assertEqual(set(out), {"strengths", "battle_state", "modifiers", "terrain_label", "morale"})
            self.assertEqual(out["battle_state"], [0, 0])
            self.assertEqual(len(out["strengths"]), 2)
            self.assertTrue(all(type(s) is int and s > 0 for s in out["strengths"]))
            self.assertEqual(len(out["morale"]), 2)
            self.assertTrue(all(type(m) is int and 0 <= m <= 6 for m in out["morale"]))
            self.assertEqual(set(out["modifiers"]), {"attacker", "defender"})
            for entries in out["modifiers"].values():
                self.assertIsInstance(entries, list)
                self.assertLessEqual(len(entries), 4)
                for entry in entries:
                    self.assertEqual(set(entry), {"label", "percent"})
                    self.assertIn(entry["label"], {"open_ground", "bunker", "sensor", "altitude", "land_guns"})
                    self.assertIs(type(entry["percent"]), int)
            if values["mode"] == "duel":
                duel_levels.add((values["attacker"]["altitude"], values["defender"]["altitude"]))
                self.assertIsNone(out["terrain_label"])
            else:
                self.assertEqual(out["terrain_label"], "rocky")
        self.assertEqual(duel_levels, {(a, d) for a in range(8) for d in range(8)})

    def test_original_modifier_witnesses(self):
        low = self.outputs["duel-alt-3-7-rules-25-50"]
        high = self.outputs["duel-alt-7-3-rules-25-50"]
        self.assertEqual(low["strengths"], [1152, 2304])
        self.assertEqual(high["strengths"], low["strengths"][::-1])
        self.assertEqual(high["modifiers"]["attacker"], low["modifiers"]["defender"])
        self.assertEqual(self.outputs["duel-alt-3-2-rules-25-50"]["modifiers"]["attacker"],
                         [{"label": "land_guns", "percent": 50}])
        for altitude in range(8):
            for target in (3, 5, 7):
                for bunker in (0, 1):
                    prefix = f"bombard-alt-{altitude}-{target}-b{bunker}-"
                    near = self.outputs[prefix + "near"]
                    far = self.outputs[prefix + "distant"]
                    self.assertEqual(near, self.outputs[prefix + "target"])
                    self.assertEqual(far, self.outputs[prefix + "none"])
                    self.assertEqual(near["strengths"][0], far["strengths"][0])
                    self.assertGreater(near["strengths"][1], far["strengths"][1])
                    label = "bunker" if bunker else "open_ground"
                    self.assertEqual(near["modifiers"]["defender"],
                                     [{"label": label, "percent": 50}, {"label": "sensor", "percent": 25}])

    def test_adapter_rejects_out_of_contract_inputs(self):
        case = self.suite["cases"][0]
        values = case["input"]
        for change in (
            {"bunker": 0}, {"sensor": "unknown"}, {"unknown": True}, {"mode": "intercept"},
            {"sensor": "target"}, {"bunker": True}, {"mode": "bombardment"},
            {"land_guns_percent": False}, {"sensor_percent": 101}, {"altitude_percent": -1},
            {"attacker": values["attacker"] | {"altitude": 3}},
            {"defender": values["defender"] | {"triad": "air"}},
            {"attacker": values["attacker"] | {"morale": 7}},
            {"defender": values["defender"] | {"armor": True}},
        ):
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                validate_case(dict(case, input=values | change))
        with self.assertRaises(ProtocolError):
            validate_case(dict(case, algorithm="combat.unknown"))
        with self.assertRaises(ProtocolError):
            validate_case(dict(case, input={}))

    def test_cli_rejects_unrecognized_executable_without_reference_dependencies(self):
        request = probe_request({"version": 1, "cases": self.suite["cases"][:1]})
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "terranx.exe"
            with fake.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = subprocess.run(
                [sys.executable, "-S", "-m", "combat.combat_artillery_original", "--exe", str(fake)],
                env={**os.environ, "PYTHONPATH": str(DIRECTORY)}, text=True,
                input=canonical(request), capture_output=True, check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256", result.stderr)
