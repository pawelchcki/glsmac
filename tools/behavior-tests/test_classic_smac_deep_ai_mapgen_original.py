"""Asset-free regression checks for Classic design, scoring, technology and ZOC."""

from collections import Counter
from itertools import product
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from classic_smac.runtime import ClassicOracle, EXECUTABLE_SHA256, EXECUTABLE_SIZE
from classic_smac_deep import ai_design, ai_mapgen, ai_score, ai_tech, ai_zoc
from compare import read_json, validate_observations
from generate_classic_smac_deep_ai_mapgen import generate
from original import ProbeError
from protocol import ProtocolError


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/classic-smac-deep-ai-mapgen.json"
RECORD = ROOT / "observations/smac-gog-classic-deep-ai-mapgen.json"


class ClassicAITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generation_and_population(self):
        self.assertEqual(CASES.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        counts = Counter(row["algorithm"] for row in self.suite["cases"])
        self.assertEqual(counts, {ai_tech.ALGORITHM: 1954, ai_score.ALGORITHM: 1213,
                                  ai_zoc.ALGORITHM: 1425, ai_design.CHASSIS: 673,
                                  ai_design.WEAPON: 553, ai_design.REACTOR: 97, ai_design.ARMOR: 72})
        for row in self.suite["cases"]:
            ai_mapgen.validate(row["algorithm"], row["input"])

    def test_repeat_two_and_entries(self):
        self.assertEqual(hashlib.sha256(RECORD.read_bytes()).hexdigest(),
                         "e73a2462564be8d1934ac2b60e284377153d05be33f4def80bb1e01e3e307568")
        ref = self.record["reference"]
        self.assertEqual((self.record["repeat"], ref["executable_sha256"], ref["engine"], ref["engine_version"]),
                         (2, EXECUTABLE_SHA256, "unicorn", "2.1.4"))
        expected = {(alg, fn, begin, end) for alg, funcs in ai_mapgen.FUNCTIONS.items()
                    for fn, begin, end in funcs}
        self.assertEqual({(r["algorithm"], r["function"], int(r["address"], 16), int(r["end"], 16))
                          for r in ref["functions"]}, expected)

    def test_rejects_wrong_same_size_binary_before_dependency_import(self):
        original_import = __import__

        def guard(name, *args, **kwargs):
            if name.split(".")[0] in ("pefile", "unicorn"):
                self.fail(f"attempted to import {name} before rejecting executable")
            return original_import(name, *args, **kwargs)

        with TemporaryDirectory() as temp:
            path = Path(temp) / "terran.exe"
            with path.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            with patch("builtins.__import__", side_effect=guard), self.assertRaisesRegex(ProbeError, "fingerprint"):
                ClassicOracle(path)

    def test_expansion_and_component_bounds(self):
        rows = self.suite["cases"]
        armor = next(r["input"] for r in rows if r["algorithm"] == ai_design.ARMOR)
        for override in ({"expansion": True}, {"components": [armor["components"][0] | {"slot": 10}]},
                         {"budget": True}, {"faction": 8}):
            with self.subTest(override=override), self.assertRaises(ProtocolError):
                ai_mapgen.validate(ai_design.ARMOR, armor | override)

    def test_valuation_grid_and_seeded_choice(self):
        profiles = set()
        for row in self.suite["cases"]:
            data = row["input"]
            if row["algorithm"] == ai_tech.ALGORITHM and data["mode"] == "value":
                self.assertEqual(self.outputs[row["id"]]["components"], data["weights"])
                if "-priority-" in row["id"]:
                    profiles.add((data["tech"], tuple(data["priorities"])))
        self.assertEqual(profiles, set(product(range(89), product(range(2), repeat=4))))
        self.assertEqual(self.outputs["choose-0-0-0--1-0"], {"selected": 87, "final_seed": 3519870697})
        self.assertEqual(self.outputs["tech-03-priority-05"],
                         {"components": [4, 7, 2, 5], "research_value": 30, "trade_value": 24})

    def test_score_rankings_design_and_visibility_witnesses(self):
        self.assertEqual(self.outputs["flags1048576-submitted-coop0-turn0"]["stored_score"], 18)
        rank = self.outputs["rank-tied-all-none-t0"]
        self.assertEqual(rank["history_slots"], [-3, 10, 10, 10, 10, 10, 10, 10])
        self.assertEqual(rank["factions_by_rank"], [0, 7, 6, 5, 4, 3, 2, 1])
        self.assertEqual(self.outputs["reactor-pr-1-end88-mask2-f7"], {"reactor_level": 2})
        self.assertEqual(self.outputs["ring-3-f6-vendetta-base"],
                         {"zoc_any": 7, "zoc_move": 0, "zoc_sea": 0, "zoc_veh": 0})
