"""Asset-free verification of the three-base Secret Project contract."""

from collections import Counter
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from economy import blocks, economy_energy_original as energy, reference_runner
from generate_smax_expansion_projects import generate
import original
from protocol import ProtocolError, canonical, fingerprint, probe_request
from smax_expansion import projects_original as adapter


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/smax-expansion-projects.json"
RECORD = ROOT / "observations/smacx-gog-2.0-smax-expansion-projects.json"


class ProjectTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_reproducible_complete_and_distinct_matrices(self):
        for _ in range(2):
            self.assertEqual(json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n",
                             CASES.read_text())
        self.assertEqual(Counter(key.split("-")[0] for key in self.outputs), {
            "sites": 512, "redundant": 175, "stockpile": 420, "allocation": 198, "stack": 128})
        self.assertEqual(len({canonical(c["input"]) for c in self.suite["cases"]}), len(self.outputs))
        for case in self.suite["cases"]:
            adapter.validate_input(case["input"])
            values = self.outputs[case["id"]]
            self.assertEqual(set(values), {"allocation", "after_projects", "before_stockpile",
                                           "before_mood", "redundant"})
            for name in set(values) - {"redundant"}:
                self.assertEqual(set(values[name]), {"economy", "psych", "labs"})
                self.assertTrue(all(type(v) is int for v in values[name].values()))
            self.assertEqual(set(values["redundant"]), {"aerospace_complex", "energy_bank"})
            self.assertTrue(all(type(v) is bool for v in values["redundant"].values()))

    def test_evidence_and_recorder_binding(self):
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual(ref["unicorn_version"], "2.1.4")
        paths = [Path(m.__file__) for m in (adapter, blocks, energy, reference_runner, original)]
        self.assertEqual(ref["source_sha256"], {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
        self.assertEqual(self.record["suite_sha256"], "2b23f2113119516ba4f9f86494cc86262374dac331272d68d21e1b947dca340b")
        self.assertEqual(fingerprint(self.record["observations"]), "2f162df6bd142ba0eb93627faa28398c6a0e718c37bc8d1039489292125bcf21")

    def test_project_site_owner_and_redundant_facilities(self):
        for faction in range(1, 8):
            for grid in adapter.PROJECT_SITES:
                for cloud in adapter.PROJECT_SITES:
                    sample = self.outputs[f"redundant-f{faction}-{grid}-{cloud}"]["redundant"]
                    self.assertEqual(sample, {"energy_bank": grid in ("local", "same_owner"),
                                              "aerospace_complex": cloud in ("local", "same_owner")})
        self.assertEqual(self.outputs["sites-unbuilt-unbuilt-unbuilt-unbuilt-bank1"]["redundant"],
                         {"energy_bank": False, "aerospace_complex": False})

    def test_energy_and_laboratory_project_witnesses(self):
        for sites, economy, labs in (
            ("unbuilt-unbuilt-unbuilt-unbuilt-bank0", 9, 10),
            ("same_owner-unbuilt-unbuilt-unbuilt-bank0", 14, 10),
            ("unbuilt-local-local-local-bank0", 18, 40),
            ("same_owner-local-local-local-bank1", 28, 40),
        ):
            with self.subTest(sites=sites):
                sample = self.outputs["sites-" + sites]
                self.assertEqual(sample["allocation"], {"economy": 9, "labs": 10, "psych": 0})
                self.assertEqual(sample["after_projects"], {"economy": economy, "labs": labs, "psych": 0})
        sample = self.outputs["allocation-p0-l10-e10000"]
        self.assertEqual([sample[key]["labs"] for key in ("allocation", "after_projects",
                                                         "before_stockpile", "before_mood")],
                         [9999, 60008, 36005, 36005])
        self.assertEqual(self.outputs["stack-1f-local-e23"]["before_mood"],
                         {"economy": 40, "labs": 39, "psych": 7})

    def test_stockpile_switches_and_ownership(self):
        for suffix, before, after in (("local-m7-11", 2, 7), ("same_owner-m7-11", 2, 7),
                                      ("foreign-m7-11", 1, 5), ("local-m-1-11", 2, 2),
                                      ("local-m7-10", 2, 2), ("local-m7-01", 2, 2)):
            sample = self.outputs["stockpile-" + suffix]
            self.assertEqual(sample["before_stockpile"]["economy"], before)
            self.assertEqual(sample["before_mood"]["economy"], after)

    def test_fixture_sites_and_production_records(self):
        case = next(c["input"] for c in self.suite["cases"]
                    if c["id"] == "stockpile-same_owner-m63-10")
        fields, mutable = adapter.fixture(case)
        bases = fields[energy.BASE]
        self.assertEqual(len(bases), 3 * adapter.BASE_STRIDE)
        self.assertEqual([bases[i * adapter.BASE_STRIDE + 4] for i in range(3)], [3, 3, 4])
        self.assertEqual(struct.unpack_from("<i", bases, 68)[0], 0)
        self.assertEqual(struct.unpack_from("<i", bases, 80)[0], -69)
        self.assertEqual(struct.unpack_from("<i", bases, 0xD4)[0], 63)
        for name, project_id in adapter.PROJECTS.items():
            value, = struct.unpack_from("<i", fields[adapter.PROJECT_TABLE], (project_id - 70) * 4)
            self.assertEqual(value, 1 if name == "planetary_energy_grid" else -1)
        self.assertTrue(all(hi <= energy.BASE + adapter.BASE_STRIDE or lo >= energy.BASE + len(bases)
                            for lo, hi in mutable))

    def test_bad_inputs(self):
        base = self.suite["cases"][0]["input"]
        invalid = [("owner", 0), ("owner", True), ("intake", -1), ("intake", 12001),
                   ("labs", True), ("psych", 6), ("mineral_surplus", 256),
                   ("current_stockpile", 1), ("previous_stockpile", None),
                   ("facilities", {}), ("facilities", ["energy_bank"] * 2),
                   ("facilities", ["invalid"]), ("facilities", [{}]), ("projects", []),
                   ("projects", {}), ("projects", base["projects"] | {"space_elevator": 0}),
                   ("projects", base["projects"] | {"space_elevator": "invalid"})]
        for field, value in invalid:
            with self.subTest(field=field, value=value), self.assertRaises(ProtocolError):
                adapter.validate_input(base | {field: value})
        for item in (dict(base, extra=True), {k: v for k, v in base.items() if k != "owner"}):
            with self.assertRaises(ProtocolError):
                adapter.validate_input(item)

    def test_asset_free_fail_closed_cli(self):
        case = deepcopy(self.suite["cases"][0])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            executable = path / "terranx.exe"
            with executable.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            for mod in ("pefile", "unicorn"):
                (path / f"{mod}.py").write_text("raise AssertionError('optional import before pin')\n")
            for algorithm, message in ((adapter.ALGORITHM, "unsupported executable SHA-256"),
                                       ("unknown.v1", "unsupported algorithm")):
                case["algorithm"] = algorithm
                result = subprocess.run(
                    [sys.executable, "-S", "-m", "smax_expansion.projects_original", "--exe",
                     str(executable)], input=canonical(probe_request({"version": 1, "cases": [case]})),
                    env={**os.environ, "PYTHONPATH": os.pathsep.join((temp, str(ROOT)))},
                    text=True, capture_output=True, check=False)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn(message, result.stderr)
                self.assertNotIn("AssertionError", result.stderr)
