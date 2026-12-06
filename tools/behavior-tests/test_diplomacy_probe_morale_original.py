"""Asset-free checks for original probe-team morale and published rate traces."""

from copy import deepcopy
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat import trace_runner
from compare import read_json, validate_observations
from diplomacy_probe import morale_original as adapter
from generate_diplomacy_probe_morale import suite
import original
from protocol import ProtocolError, canonical, fingerprint, probe_request


HERE = Path(__file__).resolve().parent


class ProbeMoraleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/diplomacy-probe-morale.json")
        cls.record = read_json(HERE / "observations/smacx-gog-2.0-diplomacy-probe-morale.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_repeat_two_and_provenance(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "9f9de6ba19201d11a215dd612e2e5349826ee7fec5df47808d9e04bfa56f3e55")
        evidence = HERE / "observations/smacx-gog-2.0-diplomacy-probe-morale.json"
        self.assertEqual(hashlib.sha256(evidence.read_bytes()).hexdigest(),
                         "2d8ca7e685fe25508fc0bff332bfb95dd197b54068638a321d4617bbc8ea8181")
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual((ref["executable_sha256"], ref["engine"], ref["engine_version"]),
                         (original.EXECUTABLE_SHA256, "unicorn", "2.1.4"))
        for key, module in (("adapter_sha256", adapter), ("oracle_sha256", original),
                            ("runner_sha256", trace_runner)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_generated_batch(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(suite(), suite())
        cases = self.suite["cases"]
        self.assertEqual(len(cases), 2069)
        self.assertEqual(len({canonical(case["input"]) for case in cases}), len(cases))
        for case in cases:
            with self.subTest(case=case["id"]):
                adapter.validate_case(case)
                output = self.outputs[case["id"]]
                self.assertEqual(set(output), {"effective_morale", "rate_return", "rate_text",
                                               "parse_gender", "parse_plurality"})
                self.assertIs(type(output["effective_morale"]), int)
                self.assertIs(type(output["rate_return"]), int)
                self.assertIn(output["effective_morale"], range(2, 7))
                self.assertEqual((output["parse_gender"], output["parse_plurality"]), (0, 0))

    def test_training_and_tech_boundaries(self):
        def morale(case_id):
            return self.outputs[case_id]["effective_morale"]
        self.assertEqual(morale("training-m0-p-4-absent-t0"), 2)
        self.assertEqual(morale("training-m6-p4-own-t3"), 6)
        self.assertEqual(morale("training-m2-p0-rival-t0"), 2)
        self.assertEqual(morale("training-m2-p0-own-t0"), 4)
        self.assertEqual(morale("training-m2-p0-absent-t3"), 5)
        self.assertEqual(morale("tech-87-8-1--1--1"), 3)
        self.assertEqual(morale("tech-88-8-1--1--1"), 2)
        self.assertEqual(morale("tech-87-128-1--1--1"), 2)
        self.assertEqual(morale("tech-87-8-1-0--2"), 2)
        self.assertEqual(morale("tech-87-8-1--1--2"), 3)
        self.assertEqual(morale("tech-87-8-0--1--1"), 2)
        for actor in range(1, 8):
            for target in range(1, 8):
                if actor != target:
                    self.assertEqual(self.outputs[f"factions-{actor}-{target}"], self.outputs["factions-1-2"])

    def test_rate_return_and_publication_witnesses(self):
        for suffix, result, text in (
            ("none-standard-r-1", -1, "100%"),
            ("none-standard-r1", 75, "75%, 60%"),
            ("ordinary-standard-r1", 75, "75%, 60%"),
            ("covert_ops-standard-r1", 50, "50%, 34%"),
            ("covert_ops-standard-r2", 0, "0%"),
            ("none-enhanced-r1", 88, "88%, 80%"),
            ("none-bypass-r1", 18, "37%, 60%"),
        ):
            with self.subTest(suffix=suffix):
                output = self.outputs[f"rates-m3-p-2-{suffix}"]
                self.assertEqual((output["rate_return"], output["rate_text"]), (result, text))

    def test_invalid_fixtures(self):
        case = self.suite["cases"][0]
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(case, algorithm="probe.unknown.v1"))
        row = dict(id=0, owners=0, improves_probe=True, prerequisites=[-1, -1])
        bad_rows = [None, [{}], [row] * 2, [row | {"id": 89}], [row | {"owners": 256}],
                    [row | {"id": False}], [row | {"improves_probe": 1}],
                    [row | {"prerequisites": [True, -1]}], [row | {"prerequisites": [-1]}]]
        checks = [{"actor": 0}, {"actor": 7}, {"target": 8}, {"unit_morale": True}, {"risk": 3},
                  {"target_probe": -5}, {"actor_probe": 5}, {"telepathic_matrix": "unbuilt"},
                  {"target_base": {}}, {"algorithmic_enhancement": 1}, {"hunter_seeker": True},
                  {"extra": 0}, *({"technologies": rows} for rows in bad_rows)]
        for changes in checks:
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                adapter.validate_case(dict(case, input=case["input"] | changes))
        missing = deepcopy(case)
        del missing["input"]["risk"]
        with self.assertRaises(ProtocolError):
            adapter.validate_case(missing)

    def test_digest_gate_without_dependencies(self):
        case = self.suite["cases"][0]
        request = canonical(probe_request({"version": 1, "cases": [case]}))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "terranx.exe"
            with path.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            result = subprocess.run(
                [sys.executable, "-S", "-m", "diplomacy_probe.morale_original", "--exe", str(path)],
                input=request, capture_output=True, text=True, cwd=HERE, check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256", result.stderr)
