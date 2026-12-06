"""Asset-free provenance, input-domain and checkpoint tests for Classic diplomacy."""

from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from classic_smac_deep import diplomacy
from classic_smac_deep.diplomacy_atrocity import ALGORITHM as ATROCITY
from compare import read_json, validate_observations
from generate_classic_smac_deep_diplomacy import suite
from protocol import ProtocolError, canonical


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/classic-smac-deep-diplomacy.json"
RECORD = ROOT / "observations/smac-gog-classic-deep-diplomacy.json"


class ClassicDiplomacyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generator_and_recording(self):
        self.assertEqual(CASES.read_text(encoding="utf-8"), json.dumps(suite(), separators=(",", ":"), sort_keys=True) + "\n")
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((ref["executable_sha256"], ref["engine"], ref["engine_version"]),
                         (EXECUTABLE_SHA256, "unicorn", "2.1.4"))
        expected = [(algorithm, name, hex(start), hex(end))
                    for algorithm in sorted(diplomacy.FUNCTIONS)
                    for name, start, end in diplomacy.FUNCTIONS[algorithm]]
        self.assertEqual([(r["algorithm"], r["function"], r["address"], r["end"])
                          for r in ref["functions"]], expected)
        cases = self.suite["cases"]
        self.assertEqual(Counter(row["algorithm"] for row in cases), {
            diplomacy.pricing.ALGORITHM: 1245, diplomacy.friction_original.ALGORITHM: 1081,
            diplomacy.council_original.ALGORITHM: 874, diplomacy.morale.ALGORITHM: 1047,
            ATROCITY: 778,
        })
        for row in cases:
            diplomacy.validate(row["algorithm"], row["input"])

    def test_wrong_digest_precedes_optional_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            exe = directory / "wrong.exe"
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            for name in ("pefile", "unicorn"):
                (directory / f"{name}.py").write_text("raise AssertionError('unexpected import')\n")
            result = subprocess.run(
                [sys.executable, "-S", "-m", diplomacy.__name__, "--exe", str(exe)],
                env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(ROOT)))}, cwd=directory,
                input=canonical({"version": 1, "cases": self.suite["cases"][:1]}),
                capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported Classic terran.exe fingerprint", result.stderr)

    def test_expansion_features_and_invalid_directed_inputs(self):
        def sample(algorithm):
            return next(row["input"] for row in self.suite["cases"] if row["algorithm"] == algorithm)

        for algorithm, overrides in [
            (diplomacy.council_original.ALGORITHM, {"aliens": [1]}),
            (diplomacy.morale.ALGORITHM, {"algorithmic_enhancement": True}),
            (diplomacy.morale.ALGORITHM, {"target_base": "covert_ops"}),
            (diplomacy.pricing.ALGORITHM, {"hq": [3, 0]}),
            (diplomacy.friction_original.ALGORITHM, {"owner": 7, "partner": 7}),
            (ATROCITY, {"skip_species_check": False}),
        ]:
            with self.subTest(algorithm=algorithm, overrides=overrides), self.assertRaises(ProtocolError):
                diplomacy.validate(algorithm, sample(algorithm) | overrides)

    def test_prices_and_probe_publication(self):
        for suffix, price in (("none", 525), ("last", 675), ("all", 1125)):
            self.assertEqual(self.outputs[f"stack4-mixed-{suffix}-pop5"],
                             {"corner_market": price, "mind_control": price})
        standard = self.outputs["rates-m3-p-2-ordinary-standard-r1"]
        self.assertEqual(standard, {"effective_morale": 3, "parse_gender": 0, "parse_plurality": 0,
                                    "rate_return": 75, "rate_text": "75%, 60%"})
        fixed = [row for row in self.suite["cases"]
                 if row["algorithm"] == diplomacy.morale.ALGORITHM and row["input"]["risk"] == -1]
        self.assertEqual(len(fixed), 70)
        for row in fixed:
            result = self.outputs[row["id"]]
            self.assertEqual(result["rate_text"], "100%")
            self.assertEqual(result["rate_return"], result["effective_morale"])

    def test_directed_friction_and_council_ties(self):
        expected = ((20, 20, 8, 2, 1), (-30, 0, 0, 7, 1), (-5, 20, 0, 4, 1))
        actual = self.outputs["directed-1-2"]["checkpoints"]
        self.assertEqual(tuple(tuple(step[k] for k in ("cached", "friction", "mood", "patience",
                                                       "reverse_patience")) for step in actual),
                         expected)
        for left, eligible in ((5, True), (6, False)):
            factions = self.outputs[f"rank-f1-left{left}-right6"]["factions"]
            self.assertEqual([row["faction"] for row in factions], list(range(1, 8)))
            self.assertEqual(factions[0], {"faction": 1, "votes": 5, "eligible": eligible})
        self.assertEqual(self.outputs["both-projects-in-final-base"]["factions"][-1],
                         {"faction": 7, "votes": 18, "eligible": True})

    def test_atrocity_notification_and_escalation_boundaries(self):
        outputs = [self.outputs[row["id"]] for row in self.suite["cases"] if row["algorithm"] == ATROCITY]
        self.assertEqual(Counter(out["checkpoint"] for out in outputs),
                         {"return": 472, "before_sanction_notice": 306})
        self.assertTrue(all(("sanctions_after_notice" in out) == (out["checkpoint"] == "before_sanction_notice")
                            for out in outputs))
        before = self.outputs["escalation-d3-n19-force1-prior0"]
        self.assertEqual((before["sanctions"], before["notice_turns_slot"], before["sanctions_after_notice"]),
                         (31, 200, 231))
        after = self.outputs["escalation-d3-n20-force1-prior0"]
        self.assertEqual((after["atrocities"], after["major_atrocities"], after["notice_turns_slot"],
                          after["reputation"], after["sanctions"]), (21, 1, -1, 6, 31))
