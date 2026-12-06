"""Asset-free checks for the technology acquisition and research reference contract."""

from collections import Counter
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from base_lifecycle import runtime
from compare import read_json, validate_observations
from diplomacy_deep import acquisition_original as adapter
from generate_diplomacy_deep_acquisition import build_suite
from original import EXECUTABLE_SHA256
from protocol import ProtocolError, fingerprint
import unicorn_runtime

ROOT = Path(__file__).resolve().parent


class AcquisitionOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/diplomacy-deep-acquisition.json")
        cls.record = read_json(ROOT / "observations/smacx-gog-2.0-diplomacy-deep-acquisition.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_reproducible_inputs_and_reference_identity(self):
        self.assertEqual(self.suite, build_suite())
        self.assertEqual(Counter(row["input"]["operation"] for row in self.suite["cases"]),
                         {"grant": 583, "research": 320, "pick": 414, "setup": 96})
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual((ref["executable_sha256"], ref["contract"]), (EXECUTABLE_SHA256, adapter.ALGORITHM))
        for key, module in (("adapter", adapter), ("runner", runtime), ("runtime", unicorn_runtime)):
            self.assertEqual(ref[key + "_sha256"], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())
        self.assertEqual(self.record["suite_sha256"], "f12344a2ca7c5578be0e709bb426d89cb2b5155080600757c7f2583d66eaac35")
        self.assertEqual(fingerprint(self.outputs), "c121f30168f9639bae5cca12f78e039c9cd0ba0ad45440ab96ef936fbe1e25d6")

    def test_wrong_executable_rejected_before_optional_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "terranx.exe"
            path.write_bytes(b"fixture")
            with patch("builtins.__import__", side_effect=AssertionError("unexpected import")):
                with self.assertRaisesRegex(unicorn_runtime.ProbeError, "unsupported executable SHA-256"):
                    runtime.BaseRuntime(path, edition="alien-crossfire")

    def test_input_rejection(self):
        for op, invalid in {
            "grant": (("tech", 89), ("tech", -1), ("faction", 0), ("owners", 256), ("share_threshold", 8),
                      ("project_owner", -1), ("researching", 1), ("source", True)),
            "research": (("cost", 0), ("defer", 1), ("owners", -1), ("credit", 401)),
            "pick": (("rotation", 4), ("seed", -1), ("seed", 2**32), ("known", 16), ("human", 0)),
            "setup": (("alien", 1), ("expansion", "yes"), ("turn", 251), ("initial_owners", -1))
        }.items():
            row = next(c for c in self.suite["cases"] if c["input"]["operation"] == op)
            for field, value in (*invalid, ("operation", []), ("unknown", 1)):
                with self.subTest(field=field, op=op), self.assertRaises(ProtocolError):
                    adapter.validate_case(row | {"input": row["input"] | {field: value}})
            with self.assertRaises(ProtocolError):
                adapter.validate_case(row | {"algorithm": "unknown"})
            with self.assertRaises(ProtocolError):
                adapter.validate_case(row | {"input": {"operation": op}})

    def test_project_threshold_and_cascading_faction_share(self):
        below = self.outputs["datalinks-4-7"]
        at = self.outputs["datalinks-12-7"]
        self.assertEqual((below["owner_mask"], below["achieved_counts"][-1], below["targets"][-1]), (6, 0, 48))
        self.assertEqual((at["owner_mask"], at["achieved_counts"][-1], at["targets"][-1]), (142, 1, -1))
        for project, owners, counts in ((0, 14, [1, 0, 0, 0, 0, 0, 0]),
                                        (5, 174, [1, 0, 0, 0, 1, 0, 1]),
                                        (7, 142, [1, 0, 0, 0, 0, 0, 1])):
            out = self.outputs[f"share-4-2-{project}"]
            self.assertEqual((out["owner_mask"], out["achieved_counts"]), (owners, counts))
        self.assertEqual(self.outputs["share-4-2-5"]["sources"], [2, 255, 255, 255, 0, 255, 0])

    def test_first_discovery_effects_and_transcendent_thought(self):
        for turn, ranking, flags, fungus in ((0, 0, 0, [0, 0, 0]), (20, 2, 64, [1, 1, 1])):
            grant = self.outputs[f"grant-1-48--2-{turn}"]
            self.assertEqual((grant["rankings"][0], grant["player_flags"][0], grant["fungus"][0]),
                             (ranking, flags, fungus))
        thought = self.outputs["grant-7-88-6-20"]
        self.assertEqual(thought["transcendent_counts"], [0, 0, 0, 0, 0, 0, 1])
        self.assertEqual((thought["sources"][-1], thought["targets"][-1]), (6, 0))

    def test_research_boundaries_free_advance_and_deferral(self):
        for scenario, expected in (
                ("0-19-1-0-0", (19, 20, 48, 0, 0, [0, 0])),
                ("0-20-0-0-0", (0, 13, -1, 1, 0, [2, 0])),
                ("0-20-1-0-0", (0, 13, -1, 2, 0, [2, 2])),
                ("0-21-1-4-0", (0, 13, -1, 1, 0, [6, 0])),
                ("0-20-1-0-1", (0, 13, 48, 0, 1, [0, 0])),
                ("21-0-1-0-0", (21, 20, 48, 0, 0, [0, 0])),
                ("21-100-1-0-0", (0, 13, -1, 2, 0, [2, 2]))):
            got = self.outputs["labs-" + scenario]
            self.assertEqual(tuple(got[k] for k in ("labs", "cost", "target", "achieved_count",
                                                     "saved_advances", "owner_masks")), expected)

    def test_blind_picker_candidate_set_weights_and_random_streams(self):
        selected = set()
        for row in self.suite["cases"]:
            data = row["input"]
            if data["operation"] != "pick":
                continue
            got = self.outputs[row["id"]]
            remaining = {t for i, t in enumerate(adapter.PICK_IDS) if not data["known"] & (1 << i)}
            self.assertIn(got["selected"], remaining or {-1})
            self.assertEqual(got["crt_rng" if data["human"] else "game_rng"], data["seed"])
            selected.add(got["selected"])
        self.assertEqual(selected, {*adapter.PICK_IDS, -1})
        out = self.outputs["pick-2-1-1-0"]
        self.assertEqual(out["weights"], [[1, 8, 1, 1], [1, 1, 8, 1], [1, 1, 1, 8], [8, 1, 1, 1]])
        self.assertEqual((out["selected"], out["game_rng"]), (10, 2868466484))

    def test_expansion_and_alien_setup_gates(self):
        for subject, reached, count, owners in (
                ("4-0-1-1-1-0", True, 3, [16, 16, 16]), ("4-1-1-1-1-0", False, 0, [0, 0, 0]),
                ("7-0-0-1-1-0", True, 1, [128, 0, 0]), ("7-0-1-0-0-0", True, 0, [0, 0, 0]),
                ("7-0-1-1-1-128", True, 3, [128, 128, 128])):
            state = self.outputs["setup-" + subject]
            self.assertEqual((state["reached_grant_block_end"], state["achieved_count"], state["owner_masks"]),
                             (reached, count, owners))
