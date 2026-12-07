"""Asset-free integrity, fixture validation and council trace witnesses."""

from copy import deepcopy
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
from diplomacy_probe import council_original
from generate_diplomacy_probe_council import generate
import original
from protocol import ProtocolError, canonical, fingerprint, probe_request


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/diplomacy-probe-council.json"
RECORD = DIRECTORY / "observations/smacx-gog-2.0-diplomacy-probe-council.json"


class CouncilTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_deterministic_inputs_and_complete_rosters(self):
        for _ in range(2):
            generated = json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n"
            self.assertEqual(generated.encode("utf-8"), CASES.read_bytes())
        self.assertEqual(len(self.outputs), 1131)
        distinct = set()
        for case in self.suite["cases"]:
            values = council_original.validate_case(case)
            distinct.add(canonical(values))
            output = self.outputs[case["id"]]
            self.assertEqual(set(output), {"factions"})
            rows = output["factions"]
            self.assertEqual([row["faction"] for row in rows], list(range(1, 8)))
            for row in rows:
                self.assertEqual(set(row), {"faction", "votes", "eligible"})
                self.assertIs(type(row["votes"]), int)
                self.assertIs(type(row["eligible"]), bool)
        self.assertEqual(len(distinct), len(self.outputs))

    def test_record_and_source_fingerprints(self):
        reference = self.record["reference"]
        self.assertEqual(hashlib.sha256(RECORD.read_bytes()).hexdigest(),
                         "a991ec21ce004964e20ca67be91d02154c87161e30c74f8315e36e311383abb8")
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["contract"], council_original.ALGORITHM)
        self.assertEqual(reference["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual((reference["engine"], reference["engine_version"]), ("unicorn", "2.1.4"))
        for key, module in (("adapter_sha256", council_original), ("runner_sha256", trace_runner),
                            ("oracle_sha256", original)):
            self.assertEqual(reference[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())
        self.assertEqual(fingerprint(self.record["observations"]), "8df9dd14c6daf9739e290c49862d398824426d8be869bcf6f6839f88a85c0cee")
        self.assertEqual(self.record["suite_sha256"], "873b3d820f7ce5ce71d6a71e1c96f59c6ffa650eb294d56181d8b8b5feab59df")

    def faction(self, case_id, faction):
        return self.outputs[case_id]["factions"][faction - 1]

    def test_project_and_vote_rule_witnesses(self):
        # Ordered examples retain the observed round-off for an odd total of 5.
        for guild, clinical, rule, votes in [
            (-1, -1, 0, 5), (0, -1, 0, 7), (-1, 0, 0, 10), (0, 0, 0, 14),
            (1, 1, 0, 5), (0, 0, 1, 14), (0, 0, 2, 0), (0, 0, 3, 14),
            (0, 0, 4, 28), (0, 0, 6, 84),
        ]:
            case_id = f"projects-pop1-guild{guild}-clinical{clinical}-rule{rule}"
            with self.subTest(case=case_id):
                self.assertEqual(self.faction(case_id, 1)["votes"], votes)
        self.assertEqual(self.faction("sixteen-bases-alternating-owners", 1)["votes"], 571)
        self.assertEqual(self.faction("both-projects-in-final-base", 7)["votes"], 18)

    def test_rank_ties_and_living_rivals(self):
        for owner in range(1, 8):
            for left, right, eligible in [(4, 4, True), (5, 5, True), (5, 6, True), (6, 6, False)]:
                case_id = f"rank-f{owner}-left{left}-right{right}"
                self.assertIs(self.faction(case_id, owner)["eligible"], eligible)
        for mask in ("00", "01", "40"):
            self.assertIs(self.faction(f"living-{mask}-human", 1)["eligible"], True)
        self.assertIs(self.faction("living-60-human", 1)["eligible"], False)
        self.assertIs(self.faction("living-60-alien", 1)["eligible"], True)
        self.assertEqual(self.faction("living-7f-alien", 7), {"faction": 7, "votes": 0, "eligible": False})
        self.assertEqual(self.faction("living-7f-expansion-off", 7), {"faction": 7, "votes": 7, "eligible": True})
        self.assertTrue(all(row["eligible"] and row["votes"] == 0
                            for row in self.outputs["no-bases"]["factions"]))

    def test_rejects_invalid_fixtures(self):
        case = self.suite["cases"][0]
        changes = [
            ("expansion", 1), ("aliens", [1, 1]), ("aliens", False), ("aliens", [False]),
            ("living", [0]), ("living", [8]), ("living", [1] * 8), ("bases", [[1, 2]] * 17),
            ("bases", [[8, 1]]), ("bases", [[1, 0]]), ("bases", [[1, 128]]), ("bases", [[2]]),
            ("bases", "invalid"), ("empath_guild_base", 4), ("clinical_immortality_base", -2),
            ("vote_rules", [{"faction": 1, "multipliers": [0]}] * 2),
            ("vote_rules", [{"faction": 1, "multipliers": [1] * 9}]),
            ("vote_rules", [{"faction": 2, "multipliers": []}]),
            ("vote_rules", [{"faction": 1, "multipliers": [True]}]),
            ("vote_rules", [{"faction": 1, "multipliers": [5]}]),
            ("vote_rules", [{"faction": 7}]), ("governor", 7),
        ]
        for field, invalid in changes:
            with self.subTest(field=field, invalid=invalid), self.assertRaises(ProtocolError):
                council_original.validate_case(dict(case, input=case["input"] | {field: invalid}))
        with self.assertRaises(ProtocolError):
            council_original.validate_case(dict(case, algorithm="diplomacy.unknown"))
        missing = deepcopy(case)
        del missing["input"]["expansion"]
        with self.assertRaises(ProtocolError):
            council_original.validate_case(missing)

    def test_wrong_digest_precedes_optional_imports(self):
        request = canonical(probe_request({"version": 1, "cases": self.suite["cases"][:1]}))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            executable = path / "terranx.exe"
            with executable.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            for module in ("pefile", "unicorn"):
                (path / f"{module}.py").write_text("raise AssertionError('optional dependency imported')\n")
            result = subprocess.run(
                [sys.executable, "-S", "-m", "diplomacy_probe.council_original", "--exe", str(executable)],
                env={**os.environ, "PYTHONPATH": os.pathsep.join((temp, str(DIRECTORY)))},
                input=request, capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsupported executable SHA-256:", result.stderr)
        self.assertNotIn("optional dependency imported", result.stderr)
        self.assertEqual(result.stdout, "")
