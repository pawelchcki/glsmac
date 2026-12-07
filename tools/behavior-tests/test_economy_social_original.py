import copy
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from economy import economy_social_original as adapter
from generate_economy_social import generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, fingerprint

ROOT = Path(__file__).parent
OBS = ROOT / "observations/smacx-gog-2.0-economy-social.json"


class SocialOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/economy-social.json")
        cls.record = read_json(OBS)
        cls.results = validate_observations(cls.record, cls.suite)

    def test_generator_schema_and_complete_policy_matrix(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(generate(), generate())
        self.assertEqual(len(self.suite["cases"]), 3704)
        inputs = set()
        for case in self.suite["cases"]:
            adapter.validate(case)
            inputs.add(fingerprint(case["input"]))
        self.assertEqual(len(inputs), len(self.suite["cases"]))
        for faction in itertools.chain(*adapter.ROSTERS):
            expected = {"social-" + faction + "-" + "".join(map(str, models))
                        for models in itertools.product(range(4), repeat=4)}
            self.assertTrue(expected.issubset(self.results))

    def test_immutable_repeat_two_evidence(self):
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["sources"], adapter.ASSET_HASHES)
        self.assertEqual(ref["adapter_sha256"], hashlib.sha256(Path(adapter.__file__).read_bytes()).hexdigest())
        self.assertEqual(fingerprint(self.record["observations"]), "fa3e49de39d1f18f47a6c8a4ced20779234124c5963c2b625bc498354592f333")

    def test_rating_units_and_all_fourteen_opening_ui_controls(self):
        ui = read_json(ROOT / "ui/observations/smacx-gog-2.0-faction-ratings.json")
        openings = validate_observations(ui, read_json(ROOT / "ui/cases/faction-ratings.json"))
        for case in self.suite["cases"]:
            values = case["input"]
            observed = self.results[case["id"]]
            self.assertEqual(set(observed), {"ratings", "innate_ratings", "upheaval_credits"})
            self.assertIs(type(observed["upheaval_credits"]), int)
            self.assertGreaterEqual(observed["upheaval_credits"], 0)
            for key in ("ratings", "innate_ratings"):
                self.assertEqual(set(observed[key]), set(adapter.RATINGS))
                self.assertTrue(all(type(v) is int for v in observed[key].values()))
            default = self.results["social-" + values["faction"] + "-0000"]
            self.assertEqual(observed["innate_ratings"], default["ratings"])
        for preset, roster in zip(("base", "expansion"), adapter.ROSTERS):
            for slot, faction in enumerate(roster):
                ui_ratings = openings[f"ratings-{preset}-{slot}"]
                ratings = self.results[f"social-{faction}-0000"]["ratings"]
                for key in ("growth", "industry"):
                    self.assertEqual(ratings[key], ui_ratings[key], (faction, key))

    def test_labeled_police_state_draft_agrees_with_ui_record(self):
        ui = read_json(ROOT / "ui/observations/smacx-gog-2.0-social-engineering-politics.json")
        evidence = validate_observations(ui, read_json(ROOT / "ui/cases/social-engineering-politics.json"))
        points = evidence["funded-doctrine-loyalty-police-state-reset-cancel-confirm"]["checkpoints"]
        draft = next(p["draft"] for p in points if p["action"] == "choose-police-state")
        self.assertEqual(draft["models"], [1, 0, 0, 0])
        ratings = self.results["social-gaians-1000"]["ratings"]
        self.assertEqual([ratings[key] for key in adapter.RATINGS], draft["ratings"])

    def test_switch_cost_boundaries(self):
        for faction, controller, difficulty in itertools.product(
                ("gaians", "caretake"), ("human", "ai"), range(6)):
            costs = [self.results[f"price-{faction}-{controller}-{difficulty}-{changes}"]["upheaval_credits"]
                     for changes in range(5)]
            self.assertEqual(costs[0], 0)
            if controller == "human" and difficulty == 0:
                self.assertEqual(costs, [0] * 5)
            else:
                self.assertEqual(costs, sorted(set(costs)))
            if controller == "ai":
                for changes, cost in enumerate(costs):
                    control = self.results[f"price-{faction}-ai-0-{changes}"]
                    self.assertEqual(cost, control["upheaval_credits"])
        alien = self.results["price-caretake-human-5-4"]["upheaval_credits"]
        human = self.results["price-gaians-human-5-4"]["upheaval_credits"]
        self.assertGreater(alien, human)

    def test_rejects_bad_inputs_before_loading_dependencies(self):
        valid = self.suite["cases"][0]
        for field, value in (("current", [1]), ("proposed", [True, 1, 2, 3]),
                             ("current", [4, 0, 0, 0]), ("faction", 7), ("human", 1),
                             ("difficulty", False), ("difficulty", 6), ("extra", None)):
            case = copy.deepcopy(valid)
            case["input"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ProtocolError):
                adapter.validate(case)
        with self.assertRaises(ProtocolError):
            adapter.validate(dict(valid, algorithm="unknown"))

    def test_cli_rejects_wrong_binary_without_site_packages(self):
        valid = self.suite["cases"][0]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "terranx.exe"
            for size, message in ((4, "expected"), (EXECUTABLE_SIZE, "SHA-256")):
                with exe.open("wb") as stream:
                    stream.truncate(size)
                proc = subprocess.run([sys.executable, "-S", adapter.__file__, "--exe", str(exe)],
                                      input=json.dumps({"version": 1, "cases": [valid]}),
                                      text=True, capture_output=True, check=False)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("unsupported executable", proc.stderr)
                self.assertIn(message, proc.stderr)
                self.assertEqual(proc.stdout, "")
            (exe.parent / "alphax.txt").write_bytes(b"modified")
            with self.assertRaisesRegex(adapter.ProbeError, "unrecognized stock rules file"):
                adapter.read_inputs(exe.parent)
