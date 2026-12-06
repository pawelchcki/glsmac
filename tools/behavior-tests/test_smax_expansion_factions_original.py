"""Asset-free provenance, schema and witnessed behavior of expansion faction rules."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from economy import blocks, economy_garrison_original, reference_runner
import generate_smax_expansion_factions as generator
import original
from protocol import ProtocolError, canonical, fingerprint
from smax_expansion import faction_tech, factions_original as adapter

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/smax-expansion-factions.json"
EVIDENCE = ROOT / "observations/smacx-gog-2.0-smax-expansion-factions.json"


class FactionRulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(EVIDENCE)
        cls.results = validate_observations(cls.record, cls.suite)

    def test_exact_generation_strict_inputs_and_record(self):
        for _ in range(2):
            self.assertEqual(CASES.read_bytes(), (json.dumps(generator.suite(), separators=(",", ":"), sort_keys=True)
                                                   + "\n").encode())
        counts = Counter()
        distinct = set()
        for case in self.suite["cases"]:
            self.assertEqual(case["algorithm"], adapter.ALGORITHM)
            data = adapter.validate_input(case["input"])
            counts[data["operation"]] += 1
            distinct.add(canonical(data))
        self.assertEqual(len(distinct), len(self.results))
        self.assertEqual(counts["ability"], 926)
        self.assertEqual(counts["psych"], 760)
        self.assertGreater(counts["tech_share"], 100)
        self.assertGreater(counts["tech_conquest"], 100)

    def test_fingerprints_and_source_bindings(self):
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["kind"], "original-executable")
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual(ref["unicorn_version"], "2.1.4")
        paths = [Path(m.__file__) for m in (reference_runner, original, blocks, adapter,
                                            faction_tech, economy_garrison_original)]
        self.assertEqual(ref["source_sha256"], {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                               for p in paths})
        self.assertEqual(self.record["suite_sha256"], "60c33ae583046c3e59a7b61118cba0365a083f737f3fed660e068767e546f33a")
        self.assertEqual(fingerprint(self.record["observations"]), "570dc16984464af26567c05a8c3d12341b2849fd22fbaced8a1daf710a86148e")

    def test_free_abilities_design_boundaries_and_rule_search(self):
        for index in range(8):
            for gate, expected in (("always", True), ("known", True), ("rival", False),
                                   ("never", False), ("unowned", False), ("disabled", False)):
                self.assertEqual(self.results[f"marine-rule-index-{index}-{gate}"], {"has_ability": expected})
        for slot in range(8):
            query = self.results[f"marine-design-{slot}-0-known"]
            self.assertEqual(query, {"has_ability": slot > 0})
            self.assertEqual(query, self.results[f"marine-design-{slot}-63-known"])
        for gate in ("known", "rival"):
            for query in (1, 26, 28):
                tail = f"-{gate}-rival-query-{query}"
                self.assertEqual(self.results["rule-order-forward" + tail], self.results["rule-order-reverse" + tail])
        for slot in range(29):
            self.assertEqual(self.results[f"free-{slot}-disabled-installed-1"], {"has_ability": True})

    def test_exact_radar_and_nethack_queries(self):
        for owner in range(1, 8):
            self.assertEqual(self.results[f"radar-{owner}-alien-1-query-1"], {"has_ability": True})
            self.assertEqual(self.results[f"radar-{owner}-alien-1-query-1.26"], {"has_ability": False})
            for host in (-1, 0, owner, owner % 7 + 1):
                prefix = f"nethack-{owner}-host-{host}-weapon-"
                self.assertEqual(self.results[prefix + "21-multi-0"], {"has_ability": host == owner})
                for sample in ("21-multi-1", "20-multi-0", "22-multi-0"):
                    self.assertEqual(self.results[prefix + sample], {"has_ability": False})

    def test_drone_and_police_rows(self):
        for n, observed in ((0, 11), (1, 10), (4, 7)):
            output = self.results[f"free-drones-pop-12-difficulty-5-nodrone-{n}"]
            self.assertEqual([row["drones"] for row in output["psych_rows"]], [observed] * 5)
            self.assertEqual(output["final"], output["psych_rows"][-1])
        for unit, disabled, enabled in (("mind_worms", 10, 9), ("spore_launcher", 10, 9),
                                        ("scout", 10, 10), ("isle", 11, 11), ("locusts", 11, 11),
                                        ("sea_psi_defender", 10, 10), ("air_psi_defender", 10, 10)):
            for flag, drones in enumerate((disabled, enabled)):
                output = self.results[f"cult-{unit}-police-0-worm-{flag}-pit-0"]
                self.assertEqual([r["drones"] for r in output["psych_rows"]], [11, 11, 11, drones, drones])
        for case in self.suite["cases"]:
            if case["input"]["operation"] == "psych":
                output = self.results[case["id"]]
                self.assertEqual(len(output["psych_rows"]), 5)
                for row in [*output["psych_rows"], output["final"]]:
                    self.assertEqual(set(row), {"drones", "talents", "superdrones"})
                    self.assertTrue(all(type(v) is int and v >= 0 for v in row.values()))

    def test_validation(self):
        ability = next(c["input"] for c in self.suite["cases"] if c["input"]["operation"] == "ability")
        psych = next(c["input"] for c in self.suite["cases"] if c["input"]["operation"] == "psych")
        for source, changes in (
            (ability, {"query": [2, 1]}), (ability, {"installed": [2, 2]}), (ability, {"query": [29]}),
            (ability, {"free_rules": [None] * 9}), (ability, {"design": 512}), (ability, {"alien": 1}),
            (ability, {"free_rules": [{"slot": 26, "gate": "bad"}]}), (ability, {"nethack_owner": -2}),
            (psych, {"brood_pit": 1}), (psych, {"nodrone": True}), (psych, {"wormpolice": 0}),
            (psych, {"faction": 0}), (psych, {"population": 0}), (psych, {"garrison": ["scout"] * 9}),
            (psych, {"garrison": ["other"]}), (psych, {"extra": 0}), (psych, {"operation": "other"}),
        ):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                adapter.validate_input(source | changes)

    def test_executable_digest_checked_before_optional_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in ("pefile", "unicorn"):
                (directory / f"{name}.py").write_text("raise AssertionError('optional import before check')\n")
            exe = directory / "other.exe"
            with exe.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            child = subprocess.run(
                [sys.executable, "-S", "-m", adapter.__name__, "--exe", str(exe)], cwd=tmp,
                input=canonical({"version": 1, "cases": self.suite["cases"][:1]}),
                env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(ROOT)))},
                capture_output=True, text=True, timeout=30)
        self.assertEqual(child.returncode, 1)
        self.assertEqual(child.stdout, "")
        self.assertIn("unsupported executable SHA-256", child.stderr)
        self.assertNotIn("AssertionError", child.stderr)
