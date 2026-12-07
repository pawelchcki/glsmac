from collections import Counter
import copy
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from economy import economy_ecology_original as adapter
from generate_economy_ecology import generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import fingerprint

ROOT = Path(__file__).parent


class EcologyOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/economy-ecology.json")
        cls.record = read_json(ROOT / "observations/smacx-gog-2.0-economy-ecology.json")
        cls.results = validate_observations(cls.record, cls.suite)

    def test_deterministic_schema_and_evidence(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(self.suite, generate())
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["unicorn_version"], "2.1.4")
        self.assertEqual(ref["functions"], [
            {"name": name, "start": hex(start), "end_exclusive": hex(end)}
            for name, start, end in adapter.FUNCTIONS])
        paths = (ROOT / "original.py", Path(adapter.__file__),
                 ROOT / "economy/blocks.py", ROOT / "economy/reference_runner.py")
        self.assertEqual(ref["source_sha256"], {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
        self.assertEqual(fingerprint(self.record["observations"]),
                         "db1e0bfa0f7034aef37716ef080307b483b5f0dddb9aeb4a1ce5cf3fb08475b7")

        self.assertEqual(len({fingerprint(c["input"]) for c in self.suite["cases"]}), 428)
        outputs = {"terraform_weight", "eco_damage", "mineral_intake", "mineral_consumption",
                   "mineral_surplus", "final_mineral_surplus", "mineral_inefficiency"}
        for case in self.suite["cases"]:
            self.assertEqual(case["algorithm"], adapter.ALGORITHM)
            adapter.validate_input(case["input"])
            values = self.results[case["id"]]
            self.assertEqual(set(values), outputs)
            self.assertTrue(all(type(v) is int for v in values.values()))
            self.assertEqual(values["mineral_surplus"], values["final_mineral_surplus"])
            self.assertGreaterEqual(values["eco_damage"], 0)

    def test_matrix_axes(self):
        groups = Counter(c["id"].split("-")[1] for c in self.suite["cases"])
        self.assertEqual(groups, {"radius": 96, "single": 21, "world": 90, "facility": 64,
                                  "clean": 150, "ledger": 7})
        world = {(i["difficulty"], i["native_life"], i["planet"])
                 for c in self.suite["cases"] if "-world-" in c["id"] for i in [c["input"]]}
        self.assertEqual(world, set(itertools.product(range(6), range(3), (-6, -2, 0, 1, 6))))
        radius = {(tuple(tile["items"]), tile["worked"], tuple(c["input"]["facilities"]))
                  for c in self.suite["cases"] if "-radius-" in c["id"] for tile in c["input"]["tiles"]}
        items = [(i,) for i in adapter.ITEMS] + [("road", "magtube", "mine"), ("farm", "soil_enricher", "solar")]
        self.assertEqual(radius, set(itertools.product(
            items, (True, False), ((), ("tree_farm",), ("hybrid_forest",), ("tree_farm", "hybrid_forest")))))

    def test_boreholes_worked_squares_and_forest_credit(self):
        for slot in range(21):
            self.assertEqual(self.results[f"ecology-single-{slot:02}"]["terraform_weight"], 10)
        # Twenty roads, populated identically except for worked status and facilities.
        self.assertEqual([self.results[f"ecology-radius-{i:03}"]["terraform_weight"]
                          for i in (0, 4, 5, 6, 7)], [20, 40, 20, 20, 0])
        self.assertEqual(self.results["ecology-world-002"]["terraform_weight"], -1)

    def test_clean_threshold_and_preserve_controls(self):
        family = {}
        for case in self.suite["cases"]:
            i = case["input"]
            if "-clean-" in case["id"] and i["clean_mineral_modifier"] == 8 and i["planet"] == 0:
                family[i["minerals"]] = self.results[case["id"]]["eco_damage"]
        self.assertEqual(family, {22: 0, 23: 0, 24: 0, 25: 2, 26: 5, 32: 19})

        facilities = (3, 19, 35, 51)  # None, Preserve, Temple of Planet, both.
        rows = [self.results[f"ecology-facility-{i:03}"] for i in facilities]
        self.assertEqual([r["eco_damage"] for r in rows], [206, 103, 103, 67])
        self.assertEqual({r["mineral_intake"] for r in rows}, {102})
        self.assertEqual({r["mineral_consumption"] for r in rows}, {7})
        ledger = self.results["ecology-ledger-0"]
        self.assertEqual((ledger["mineral_intake"], ledger["mineral_consumption"],
                          ledger["final_mineral_surplus"]), (3, 48, -45))

    def test_cli_rejects_bad_requests_and_binaries_without_dependencies(self):
        def run(exe, case):
            proc = subprocess.run([sys.executable, "-S", adapter.__file__, "--exe", str(exe)],
                                  input=json.dumps({"version": 1, "cases": [case]}),
                                  capture_output=True, text=True, check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            return proc.stderr

        valid = self.suite["cases"][0]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "terranx.exe"
            self.assertIn("unsupported algorithm", run(exe, dict(valid, algorithm="unknown")))
            repeated = {"slot": 1, "items": [], "worked": True}
            for field, value, reason in (
                ("minerals", True, "minerals"), ("planet", 7, "planet"), ("extra", None, "fields"),
                ("transcendent_techs", 81, "exceeds"), ("facilities", ["hybrid_forest"] * 2, "distinct"),
                ("tiles", [repeated] * 2, "duplicate radius"), ("tiles", [dict(repeated, worked=0)], "worked"),
                ("tiles", [dict(repeated, slot=21)], "slot"), ("tiles", [dict(repeated, items=["unknown"])], "distinct"),
            ):
                case = copy.deepcopy(valid)
                case["input"][field] = value
                with self.subTest(field=field, value=value):
                    self.assertIn(reason, run(exe, case))
            for size, reason in ((1, "expected"), (EXECUTABLE_SIZE, "SHA-256")):
                with exe.open("wb") as stream:
                    stream.truncate(size)
                self.assertIn(reason, run(exe, valid))
