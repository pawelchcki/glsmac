"""Asset-free integrity, validation and boundary checks for pod and artifact traces."""

from collections import Counter
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from compare import read_json, validate_observations
from generate_planet_events_pods import generate
import original
from planet_events import pods_original as pods
from protocol import ProtocolError, canonical

ROOT = Path(__file__).parent
COUNTS = {"monolith": 894, "artifact_pod": 336, "artifact_base": 372, "artifact_study": 320, "artifact_leap": 1032}


class PlanetEventsPodsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/planet-events-pods.json")
        cls.record = read_json(ROOT / "observations/smacx-gog-2.0-planet-events-pods.json")
        cls.cases = cls.suite["cases"]
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_exact_generator_reproduction_and_unique_fixtures(self):
        self.assertEqual(self.suite, generate())
        fixtures = [pods.validate_case(case) for case in self.cases]
        self.assertEqual(Counter(d["query"] for d in fixtures), COUNTS)
        self.assertEqual(len(set(map(canonical, fixtures))), sum(COUNTS.values()))

    def test_record_provenance(self):
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["kind"], "original-executable")
        self.assertEqual(ref["contract"], pods.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual(ref["engine"], "unicorn")
        self.assertEqual(ref["engine_version"], "2.1.4")

    def test_wrong_digest_precedes_optional_imports(self):
        import builtins
        real_import = builtins.__import__

        def guard(name, *args, **kwargs):
            self.assertNotIn(name.split(".")[0], ("pefile", "unicorn"))
            return real_import(name, *args, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wrong.exe"
            with path.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            with patch("builtins.__import__", guard), self.assertRaisesRegex(original.ProbeError, "SHA-256"):
                original.load_image(path)

    def test_rejects_malformed_and_ambiguous_fixtures(self):
        def sample(query):
            return next(c["input"] for c in self.cases if c["input"]["query"] == query)
        for query, invalid in (
                ("monolith", {"morale": True}), ("monolith", {"home_base": 1}),
                ("artifact_pod", {"bases": [[0, False]]}), ("artifact_pod", {"bases": [[1, 1]]}),
                ("artifact_pod", {"bases": [[1, False]] * 25}),
                ("artifact_leap", {"prerequisites": [True, 4]}), ("artifact_leap", {"prerequisites": [4]}),
                ("artifact_base", {"translator_base": -2}), ("artifact_base", {"guess": 1}),
                ("artifact_study", {"seed": -1}), ("artifact_study", {"base": -1, "linked": True})):
            with self.subTest(query=query, invalid=invalid), self.assertRaises(ProtocolError):
                pods.validate_case({"algorithm": pods.ALGORITHM, "input": sample(query) | invalid})
        with self.assertRaises(ProtocolError):
            pods.validate_case({"algorithm": "unknown", "input": sample("monolith")})

    def test_project_boundary_and_both_mineral_fields(self):
        self.assertEqual(self.outputs["artifact_base-0003"],
                         {"route": "continue", "minerals": 99, "mineral_snapshot": 0,
                          "previous_item": -1, "call_vehicle": None})
        self.assertEqual(self.outputs["artifact_base-0004"],
                         {"route": "consume_call", "minerals": 150, "mineral_snapshot": 150,
                          "previous_item": -70, "call_vehicle": 0})
        for case in self.cases:
            d = case["input"]
            if d["query"] == "artifact_base" and d["base"] == d["translator_base"]:
                self.assertEqual(self.outputs[case["id"]]["route"], "study_call")

    def test_pod_capacity_and_counter_before_artifact_explorer_reroll(self):
        self.assertEqual(self.outputs["artifact_pod-0180"],
                         {"route": "spawn_call", "spawn_arguments": [7, 1, 4, 2], "pod_awards_after": 4})
        self.assertEqual(self.outputs["artifact_pod-0181"],
                         {"route": "reroll", "spawn_arguments": None, "pod_awards_after": 4})
        self.assertEqual(self.outputs["artifact_pod-0184"],
                         {"route": "reroll", "spawn_arguments": None, "pod_awards_after": 3})

    def test_elite_and_unarmed_monolith_controls(self):
        decisions = set()
        for case in self.cases:
            data = case["input"]
            if data["query"] != "monolith":
                continue
            result = self.outputs[case["id"]]
            self.assertIn(result["effective_morale"], range(7))
            decisions.add(result["wants_monolith"])
            if data["weapon_rating"] == 0 or data["upgraded"] or data["morale"] == 6:
                self.assertFalse(result["wants_monolith"])
        self.assertEqual(decisions, {True, False})
        self.assertEqual(self.outputs["monolith-0370"], {"effective_morale": 6, "wants_monolith": False})

    def test_leap_faction_rank_and_weapon_boundaries(self):
        for case_id, eligible in (("artifact_leap-0653", True), ("artifact_leap-0658", False),
                                  ("artifact_leap-0718", False)):
            self.assertEqual(self.outputs[case_id], {"valid_tech_leap": eligible})

    def test_seeded_study_award_and_no_candidate(self):
        self.assertEqual(self.outputs["artifact_study-0012"],
                         {"award_arguments": [7, 12, 0, 0], "base_flags": 1024, "player_flags": 16,
                          "seed_after": 3539360597})
        self.assertEqual(self.outputs["artifact_study-0014"]["award_arguments"], [7, 2, 0, 0])
        self.assertEqual(self.outputs["artifact_study-0254"],
                         {"award_arguments": None, "base_flags": 1024, "player_flags": 16, "seed_after": 42})
        self.assertEqual(self.outputs["artifact_study-0288"],
                         {"award_arguments": None, "base_flags": None, "player_flags": 276, "seed_after": 127})
        self.assertEqual(self.outputs["artifact_study-0290"]["award_arguments"], [2, 80, 0, 0])


if __name__ == "__main__":
    unittest.main()
