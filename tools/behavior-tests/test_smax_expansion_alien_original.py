"""Asset-free checks for the Progenitor counts and Council convening reference."""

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
from generate_smax_expansion_alien import generate
import original
from protocol import ProtocolError, canonical, fingerprint, probe_request
from smax_expansion import alien_original as alien


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/smax-expansion-alien.json"
EVIDENCE = ROOT / "observations/smacx-gog-2.0-smax-expansion-alien.json"


class AlienReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(EVIDENCE)
        cls.results = validate_observations(cls.record, cls.suite)

    def test_exact_generation_and_complete_distinct_inputs(self):
        self.assertEqual(CASES.read_bytes(), (json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n").encode())
        counts = Counter()
        distinct = set()
        for case in self.suite["cases"]:
            values = alien.validate_case(case)
            counts[values["operation"]] += 1
            distinct.add(canonical(values))
        self.assertEqual(counts, {"generators": 890, "convene": 1033})
        self.assertEqual(len(distinct), len(self.results))

    def test_every_player_has_native_return_and_optional_counter(self):
        for case in self.suite["cases"]:
            output = self.results[case["id"]]
            self.assertEqual(set(output), {"factions"})
            rows = output["factions"]
            self.assertEqual([row["faction"] for row in rows], list(range(1, 8)))
            for row in rows:
                if case["input"]["operation"] == "generators":
                    self.assertEqual(set(row), {"faction", "active", "active_without_counter", "undersized"})
                    for key in ("active", "undersized", "active_without_counter"):
                        self.assertIs(type(row[key]), int)
                        self.assertGreaterEqual(row[key], 0)
                    self.assertEqual(row["active"], row["active_without_counter"])
                    self.assertLessEqual(row["active"] + row["undersized"], len(case["input"]["bases"]))
                else:
                    self.assertEqual(set(row), {"faction", "can_convene"})
                    self.assertIs(type(row["can_convene"]), bool)

    def test_recording_provenance(self):
        self.assertEqual(fingerprint(self.record["observations"]),
                         "87e1c99e26de1c647618e7f059da330e3093ac168975754450da8ed3afb934ad")
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual((ref["contract"], ref["engine"], ref["engine_version"]),
                         (alien.ALGORITHM, "unicorn", "2.1.4"))
        for key, module in (("adapter_sha256", alien), ("oracle_sha256", original), ("runner_sha256", trace_runner)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_invalid_fixtures_fail_before_recording(self):
        generator, council = (next(c for c in self.suite["cases"] if c["input"]["operation"] == op)
                              for op in ("generators", "convene"))
        for case, changes in (
            (generator, {"operation": "other"}), (generator, {"bases": None}),
            (generator, {"bases": [[0, 1, 2]]}), (generator, {"bases": [[7, 128, 2]]}),
            (generator, {"bases": [[1, True, 2]]}), (generator, {"bases": [[1, 3]]}),
            (generator, {"bases": [[1, 1, 8]]}), (generator, {"bases": [[1, 1, 2]] * 25}),
            (generator, {"alien_mask": 255}), (generator, {"minimum_population": 0}),
            (generator, {"minimum_population": 1000}), (generator, {"extra": 1}),
            (council, {"current_player": 0}), (council, {"guild_owner": 8}),
            (council, {"sunspot_turns": -1}), (council, {"human_mask": True}),
            (council, {"living_mask": 256}), (council, {"commlink_masks": [0] * 8}),
            (council, {"alternate_contact_masks": [2] + [0] * 6}),
            (council, {"pbem": 1}), (council, {"editor": "yes"}),
        ):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                alien.validate_case(dict(case, input=case["input"] | changes))
        with self.assertRaises(ProtocolError):
            alien.validate_case(dict(council, algorithm="other.v1"))
        with self.assertRaises(ProtocolError):
            alien.validate_case(dict(generator, input={"operation": "generators"}))

    def test_wrong_digest_precedes_emulator_or_pe_import(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            executable = path / "terranx.exe"
            with executable.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            for name in ("unicorn", "pefile"):
                (path / f"{name}.py").write_text("raise AssertionError('optional import attempted')\n")
            request = probe_request({"version": 1, "cases": self.suite["cases"][:1]})
            proc = subprocess.run(
                [sys.executable, "-S", "-m", "smax_expansion.alien_original", "--exe", str(executable)],
                env={**os.environ, "PYTHONPATH": os.pathsep.join((temp, str(ROOT)))},
                input=canonical(request), capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("unsupported executable SHA-256", proc.stderr)
        self.assertNotIn("optional import attempted", proc.stderr)
        self.assertEqual(proc.stdout, "")

    def test_population_threshold_and_generator_facility_witnesses(self):
        for identity, slot, active, undersized in (
            ("generator-boundary-10-f1-bits0", 1, 0, 1),
            ("generator-boundary-10-f1-bits2", 1, 2, 2),
            ("generator-boundary-10-f1-bits2", 2, 1, 0),
            ("generator-boundary-10-f1-bits2", 3, 0, 0),
            ("generator-boundary-127-f7-bits2", 7, 2, 2),
            ("generator-sites-ff", 1, 2, 1),
            ("generator-sites-ff", 4, 2, 0),
            ("generator-24-sites", 7, 15, 9),
            ("generator-empty", 7, 0, 0),
        ):
            with self.subTest(case=identity, slot=slot):
                self.assertEqual(self.results[identity]["factions"][slot - 1],
                                 {"faction": slot, "active": active, "active_without_counter": active,
                                  "undersized": undersized})

    def test_convening_alien_contact_and_session_witnesses(self):
        # Expected player sets come from the stored record for these worlds.
        for identity, allowed in (
            ("convene-roster-82-complete", [2, 3, 4, 5, 6]),
            ("convene-link-f1-to7-missing", [2, 3, 4, 5, 6, 7]),
            ("convene-link-f1-to7-alternate", [1, 2, 3, 4, 5, 6, 7]),
            ("convene-link-f1-to7-domestic-guild", [1, 2, 3, 4, 5, 6, 7]),
            ("convene-link-f1-to7-foreign-guild", [2, 3, 4, 5, 6, 7]),
            ("convene-mode-player7-humansfe-08", [1, 2, 4, 5, 6, 7]),
            ("convene-block-guild2-spots0-10", [2]),
            ("convene-block-guild2-spots0-11", []),
            ("convene-block-guild2-spots1-00", []),
        ):
            with self.subTest(case=identity):
                self.assertEqual([row["faction"] for row in self.results[identity]["factions"]
                                  if row["can_convene"]], allowed)
