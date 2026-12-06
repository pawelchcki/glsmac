"""Asset-free checks for Classic's complete synthetic climate and map matrix."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256
from classic_smac_deep import ai_map
from compare import read_json, validate_observations
from generate_classic_smac_deep_ai_map import generate
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/classic-smac-deep-ai-map.json"
RECORD = ROOT / "observations/smac-gog-classic-deep-ai-map.json"


class ClassicMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generation_and_input_bounds(self):
        self.assertEqual(CASES.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        rows = self.suite["cases"]
        self.assertEqual(Counter(row["algorithm"] for row in rows),
                         {ai_map.ELEVATION: 2258, ai_map.EDIT: 512, ai_map.BONUS: 1664})
        self.assertEqual(len({(r["algorithm"], fingerprint(r["input"])) for r in rows}), len(rows))
        for row in rows:
            ai_map.validate(row["algorithm"], row["input"])
        for update in ({"x": 20}, {"sea_level": -65}, {"contour": True}, {"extra": 0}):
            with self.subTest(update=update), self.assertRaises(ProtocolError):
                ai_map.validate(ai_map.ELEVATION, rows[0]["input"] | update)

    def test_capture_provenance(self):
        self.assertEqual(hashlib.sha256(RECORD.read_bytes()).hexdigest(),
                         "db609ed1e9ff39ac27675318bc3d7ffbedd859f24d38ceec8b8193d2e96ba8f1")
        ref = self.record["reference"]
        self.assertEqual((self.record["repeat"], ref["executable_sha256"], ref["engine"], ref["engine_version"]),
                         (2, EXECUTABLE_SHA256, "unicorn", "2.1.4"))
        expected = {(alg, fn, begin, end) for alg, funcs in ai_map.FUNCTIONS.items()
                    for fn, begin, end in funcs}
        self.assertEqual({(r["algorithm"], r["function"], int(r["address"], 16), int(r["end"], 16))
                          for r in ref["functions"]}, expected)

    def test_readback_and_signed_elevation(self):
        for row in self.suite["cases"]:
            values = row["input"]
            output = self.outputs[row["id"]]
            if row["algorithm"] == ai_map.EDIT:
                self.assertEqual(output["climate_set"]["region"], values["region"])
                self.assertEqual(output["rocky_set"]["climate"], output["climate_set"]["climate"])
                self.assertEqual(output["region_set"], output["rocky_set"] | {"region": values["region_to"]})
                self.assertEqual(output["region_at"], values["region_to"])
            elif row["algorithm"] == ai_map.ELEVATION:
                self.assertEqual(output["contour"], values["contour"])
        self.assertEqual(self.outputs["contour-0-1"],
                         {"altitude": 0, "contour": 1, "elevation_m": -2934, "ocean": 1})

    def test_full_cross_edition_evidence(self):
        archive = read_json(ROOT / "observations/smacx-gog-2.0-ai-mapgen-map.json")
        shared = read_json(ROOT / "cases/ai-mapgen-map.json")
        self.assertEqual(self.suite["cases"], shared["cases"])
        expected = validate_observations(archive, shared)
        self.assertEqual(self.outputs, expected)
