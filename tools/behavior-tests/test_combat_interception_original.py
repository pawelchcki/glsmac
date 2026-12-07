"""Asset-free validation of original dispatch, map occupancy and stack evidence."""

from copy import deepcopy
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat import combat_interception_original as adapter, trace_runner
from compare import read_json, validate_observations
from generate_combat_interception import stationed, suite
import original
from protocol import ProtocolError, canonical, fingerprint, probe_request


HERE = Path(__file__).resolve().parent


class InterceptorDispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/combat-interception.json")
        cls.record = read_json(HERE / "observations/smacx-gog-2.0-combat-interception.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_reference_hashes_and_generation(self):
        generated = suite()
        self.assertEqual(self.suite, generated)
        self.assertEqual(generated, suite())
        self.assertEqual(len({canonical(row["input"]) for row in generated["cases"]}), 1215)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "b19ef2ebf5d4f12c36a8fdf069b5581b57070e1cfeeefe35ed4f5e381f63d220")
        ref = self.record["reference"]
        self.assertEqual((ref["contract"], ref["executable_sha256"], ref["engine_version"]),
                         (adapter.ALGORITHM, original.EXECUTABLE_SHA256, "2.1.4"))
        for key, module in (("adapter_sha256", adapter), ("oracle_sha256", original),
                            ("runner_sha256", trace_runner)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_dispatch_roster_tiles_and_stack_links(self):
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                inputs = adapter.validate_case(case)
                out = self.outputs[case["id"]]
                self.assertEqual(set(out), {"dispatched", "lift", "units", "tiles"})
                self.assertIs(type(out["dispatched"]), int)
                self.assertIn(out["dispatched"], (0, 1))
                self.assertEqual(set(out["lift"]), {"position", "vehicle"})
                self.assertEqual(out["lift"]["vehicle"], -1)
                if out["dispatched"]:
                    self.assertIn(out["lift"]["position"], [unit["position"] for unit in inputs["units"]])
                    self.assertTrue(any(row["position"] == inputs["target"] and row["order"] == 0
                                        for row in out["units"]))
                else:
                    self.assertEqual(out["lift"]["position"], [-1, -1])
                for i, (row, initial) in enumerate(zip(out["units"], inputs["units"], strict=True)):
                    self.assertEqual(set(row), {"position", "state", "damage", "order", "next", "previous"})
                    self.assertEqual(row["damage"], initial["damage"])
                    if not out["dispatched"]:
                        for key in ("position", "order", "state"):
                            self.assertEqual(row[key], initial[key])
                    for link, reverse in (("next", "previous"), ("previous", "next")):
                        self.assertIn(row[link], range(-1, len(out["units"])))
                        if row[link] != -1:
                            neighbor = out["units"][row[link]]
                            self.assertNotEqual(row[link], i)
                            self.assertEqual((neighbor[reverse], neighbor["position"]), (i, row["position"]))
                positions = sorted({tuple(inputs["target"])} | {tuple(u["position"]) for u in inputs["units"]})
                self.assertEqual([tuple(tile["position"]) for tile in out["tiles"]], positions)
                for tile in out["tiles"]:
                    self.assertEqual(set(tile), {"position", "items", "occupant"})
                    occupied = any(row["position"] == tile["position"] for row in out["units"])
                    self.assertEqual(bool(tile["items"] & 2), occupied)

    def test_dispatch_witnesses(self):
        out = self.outputs
        self.assertEqual(out["reach-0-base-0-14-4"]["dispatched"], 1)
        self.assertEqual(out["reach-1-base-0-14-4"]["dispatched"], 0)
        self.assertEqual(out["gate-air-1-2"]["dispatched"], 0)
        self.assertEqual(out["gate-air-0-1"]["dispatched"], 0)
        self.assertEqual(out["choice-00-00"]["lift"]["position"], [10, 4])
        self.assertEqual(out["choice-27-00"]["lift"]["position"], [6, 4])
        for reverse in (0, 1):
            self.assertEqual(out[f"carrier-1-1-1-{reverse}-4"]["dispatched"], 1)
            self.assertEqual(out[f"carrier-0-1-1-{reverse}-4"]["dispatched"], 0)
            self.assertEqual(out[f"carrier-1-0-1-{reverse}-4"]["dispatched"], 0)
        pair = out["stack-6-6-1-2-3004304"]["units"]
        self.assertEqual([(row["position"], row["next"], row["previous"]) for row in pair],
                         [([6, 4], 1, -1), ([6, 4], -1, 0)])

    def test_invalid_fixtures(self):
        case = self.suite["cases"][0]
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(case, algorithm="combat.unknown"))
        for changes in ({"flat": 0}, {"target": [16, 0]}, {"target": [1, 0]}, {"units": [None] * 3},
                        {"units": [stationed((4, 4)), stationed((4, 4), site="airbase")]},
                        {"units": [stationed((0, 0), owner=2)]}):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                adapter.validate_case(dict(case, input=case["input"] | changes))
        for changes in ({"owner": 3}, {"damage": 10}, {"offense": 0}, {"state": 1}, {"reactor": True},
                        {"site": "bunker"}, {"position": [0, -2]}, {"order": 24}, {"carrier_deck": True}):
            trial = deepcopy(case)
            trial["input"]["units"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                adapter.validate_case(trial)

    def test_wrong_digest_on_asset_free_command_line(self):
        request = canonical(probe_request({"version": 1, "cases": self.suite["cases"][:1]}))
        with tempfile.TemporaryDirectory() as directory:
            exe = Path(directory) / "terranx.exe"
            with exe.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            result = subprocess.run([sys.executable, "-S", "-m", "combat.combat_interception_original",
                                     "--exe", str(exe)], input=request, capture_output=True,
                                    text=True, cwd=HERE, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsupported executable SHA-256", result.stderr)
        self.assertEqual(result.stdout, "")
