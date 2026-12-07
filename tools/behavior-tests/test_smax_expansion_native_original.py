"""Asset-free checks for the native vehicle and predefined artillery reference."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat import trace_runner
from compare import read_json, validate_observations
from generate_smax_expansion_native import generate
import original
from protocol import ProtocolError, canonical, fingerprint
from smax_expansion import native_original as native


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/smax-expansion-native.json"
RECORD = ROOT / "observations/smacx-gog-2.0-smax-expansion-native.json"


class NativeReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_exact_generation_unique_inputs_and_output_domains(self):
        self.assertEqual(CASES.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        counts = Counter()
        controls = set()
        for case in self.suite["cases"]:
            values = native.validate_case(case)
            controls.add(canonical(values))
            counts[values["query"]] += 1
            output = self.outputs[case["id"]]
            if values["query"] == "artillery":
                self.assertEqual(set(output), {"excluding_sea", "including_sea"})
                self.assertTrue(all(type(v) is int and v in (0, 1) for v in output.values()))
            else:
                self.assertEqual(set(output), {"lifecycle"})
                self.assertIs(type(output["lifecycle"]), int)
                self.assertIn(output["lifecycle"], range(7))
        self.assertEqual(counts, {"artillery": 752, "tower": 712, "lifecycle": 720})
        self.assertEqual(len(controls), len(self.outputs))

    def test_provenance(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["suite_sha256"],
                         "710884d27b0472d5b8280897288d05bff93094c0adfa133a5de959fc678e4fcc")
        self.assertEqual(fingerprint(self.record["observations"]),
                         "292ac1a91f2dac0be6376ee44ca850d7d9aa9a3a7980df83ecf7db87ad49bca8")
        ref = self.record["reference"]
        self.assertEqual(ref["kind"], "original-executable")
        self.assertEqual(ref["contract"], native.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual((ref["engine"], ref["engine_version"]), ("unicorn", "2.1.4"))
        for key, module in (("adapter_sha256", native), ("runner_sha256", trace_runner),
                            ("oracle_sha256", original)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_non_tower_turn_vehicle_and_faction_history_witnesses(self):
        for prototype, turn, flags, state, expected in (
                (8, 44, 0, 0, 0), (8, 45, 0, 0, 1), (10, 45, 0, 0, 2),
                (14, 89, 8, 256, 3), (15, 90, 8, 256, 4), (10, 45, 24, 256, 6),
                (8, 249, 0, 0, 3), (8, 250, 0, 0, 4), (8, 329, 0, 0, 4),
                (8, 330, 0, 0, 6), (8, 1000, 24, 256, 6)):
            key = f"life-unit{prototype}-turn{turn}-flags{flags}-state{state}"
            self.assertEqual(self.outputs[key]["lifecycle"], expected, key)
        for opponent, major, tectonic, expected in (
                (0, 7, 5, 1), (1, 0, 0, 1), (1, 1, 0, 2), (7, 0, 1, 2), (7, 7, 5, 3)):
            self.assertEqual(self.outputs[f"history-unit14-op{opponent}-major{major}-tect{tectonic}"],
                             {"lifecycle": expected})

    def test_tower_altitude_density_and_polar_seam(self):
        for label in ("fungus", "altitude"):
            for mask, grade in (("00", 0), ("03", 0), ("07", 1), ("5a", 2),
                                ("fe", 5), ("ff", 6)):
                self.assertEqual(self.outputs[f"tower-{label}-{mask}"]["lifecycle"], grade)
        self.assertEqual([self.outputs[f"tower-uniform-altitude-{level}"]["lifecycle"]
                          for level in range(8)], [0, 0, 6, 6, 6, 6, 6, 6])
        self.assertEqual(self.outputs["tower-map-0-0-flat0-ffffffff"], {"lifecycle": 3})
        self.assertEqual(self.outputs["tower-map-0-0-flat1-ffffffff"], {"lifecycle": 1})
        self.assertEqual(self.outputs["tower-map-0-0-flat1-f5a7c939"], {"lifecycle": 0})

    def test_spore_launcher_slot_and_sea_mode(self):
        for unit, triad, attack, armor, bits, expected in (
                (15, 0, -1, -1, 32768, (1, 1)), (14, 0, -1, -1, 32768, (0, 0)),
                (15, 0, -1, -1, 0, (0, 0)), (15, 1, -1, -1, 0, (0, 1)),
                (15, 2, -1, -1, 32768, (0, 0)), (16, 1, 6, 3, 0, (0, 1)),
                (16, 1, 6, -1, 0, (0, 0)), (2, 0, 1, 0, 32768, (1, 1))):
            key = f"arty-unit{unit}-triad{triad}-w{attack}-a{armor}-bits{bits}"
            self.assertEqual(self.outputs[key], dict(zip(("excluding_sea", "including_sea"), expected)))

    def test_invalid_fixtures(self):
        inputs = {case["input"]["query"]: case for case in self.suite["cases"]}
        for query, options in (
                ("tower", {"x": 0, "y": 1}), ("tower", {"upper_altitude": 8}),
                ("tower", {"fungus_tiles": -1}), ("tower", {"upper_tiles": 2**32}),
                ("tower", {"flat": 1}), ("tower", {"prototype": 19}),
                ("lifecycle", {"prototype": 19}), ("lifecycle", {"turn": -1}),
                ("lifecycle", {"vehicle_state": True}), ("lifecycle", {"opponent": 8}),
                ("lifecycle", {"tectonic_detonations": -1}), ("lifecycle", {"vehicle_flags": 65536}),
                ("artillery", {"prototype": 64}), ("artillery", {"weapon_rating": -129}),
                ("artillery", {"armor_rating": 128}), ("artillery", {"ability_bits": 2**32}),
                ("artillery", {"triad": True}), ("artillery", {"query": []})):
            case = inputs[query]
            with self.subTest(query=query, options=options), self.assertRaises(ProtocolError):
                native.validate_case(dict(case, input=case["input"] | options))
        for case in (dict(inputs["tower"], algorithm="unknown"), dict(inputs["tower"], input={})):
            with self.assertRaises(ProtocolError):
                native.validate_case(case)

    def test_fingerprint_checked_before_optional_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            exe = directory / "wrong.exe"
            with exe.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            for name in ("unicorn", "pefile"):
                (directory / f"{name}.py").write_text("raise AssertionError('unexpected import')\n")
            result = subprocess.run(
                [sys.executable, "-S", "-m", native.__name__, "--exe", str(exe)], cwd=tmp,
                env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(ROOT)))},
                input=canonical({"version": 1, "cases": self.suite["cases"][:1]}),
                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256:", result.stderr)


if __name__ == "__main__":
    unittest.main()
