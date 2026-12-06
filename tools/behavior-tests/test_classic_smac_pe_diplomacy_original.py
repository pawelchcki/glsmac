"""Asset-free checks for the Classic treaty, trade, probe and acquisition records."""

from collections import Counter
import hashlib
from pathlib import Path
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256
from classic_smac_events.diplomacy_original import BaseRuntime, TOPICS
from classic_smac_events.diplomacy_scope import projection
from compare import read_json, validate_observations
from generate_classic_smac_pe_diplomacy import generate
from protocol import fingerprint
from unicorn_runtime import ProbeError


ROOT = Path(__file__).resolve().parent
SUITE = "320090e98062b3e74fe523d1d045c537042b073a7145fbbdddd86bafa5ae6f8a"
OBSERVATIONS = "7355ae700d6ee931175158cb36c9cb1a5add7c67a75d5ee86bffec89120cf2b9"


class DiplomacyOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-pe-diplomacy.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-pe-diplomacy.json")
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.cases = {case["id"]: case for case in cls.suite["cases"]}

    def test_complete_reproducible_catalog(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(len(self.cases), 7700)
        self.assertEqual(Counter(case["algorithm"] for case in self.cases.values()), {
            "diplomacy.bilateral_treaty_transitions.v1": 2626,
            "diplomacy.negotiated_trade.v1": 2252,
            "probe.field_quote_base_actions_and_theft_scan.v1": 1409,
            "technology.acquisition_and_research.v1": 1413,
        })
        for case in self.cases.values():
            validate, _ = TOPICS[case["algorithm"]]
            validate(case)
        self.assertEqual(self.record["suite_sha256"], SUITE)
        self.assertEqual(fingerprint(self.record["observations"]), OBSERVATIONS)

    def test_repeat_and_provenance(self):
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((ref["engine_version"], ref["pefile_version"]), ("2.1.4", "2024.8.26"))
        files = {"diplomacy_original.py", *(f"diplomacy_{topic}.py" for topic in
                 ("acquisition", "probe", "trade", "treaty"))}
        self.assertEqual(set(ref["adapter_files"]), files)
        for name in files:
            path = ROOT / "classic_smac_events" / name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), ref["adapter_files"][name])

    def test_fingerprint_gate_runs_before_pe_loader(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "terran.exe"
            path.write_bytes(b"synthetic fixture")
            with self.assertRaisesRegex(ProbeError, "unsupported executable SHA-256"):
                BaseRuntime(path, edition="classic")

    def test_directed_transitions_and_contact(self):
        steps = self.outputs["bit-0-agenda_on"]["checkpoints"]
        self.assertEqual([row["agenda"] for row in steps], [[3137, 2657], [3136, 2656], [3137, 2657]])
        self.assertEqual(self.outputs["unmet-1-2-0"]["notices"], [{"key": "ERADICATED", "duration_ms": 5000}])
        case_id = "contact-2-0-0-0-0-0"
        self.assertTrue(projection(self.cases[case_id]))
        self.assertEqual(self.outputs[case_id]["checkpoint"], "invitation_dispatch")

    def test_loan_and_map_state(self):
        loan = self.outputs["loan-505-2-1-0"]
        self.assertEqual(loan["energy"], [168, 337])
        self.assertEqual(loan["balance"], [300, 0])
        self.assertEqual(loan["payment"], [3, 0])
        self.assertEqual(loan["events"], [
            {"dialog": "ENERGYLOAN2", "numbers": [168, 3, 100]}, {"console_refresh": 1},
        ])
        result = self.outputs["maps-1-2--1-0"]
        self.assertEqual(result["map_trade_flag"], 1)
        self.assertEqual(result["tiles"][1]["known"], [4369, 12835, 17476, 34952, 4368, 8736, 17472])

    def test_field_offer_and_seeded_theft(self):
        quote = self.outputs["price-p-6-c1-combat-e0-b33"]
        self.assertEqual((quote["quote_credits"], quote["available_credits"]), (14, 400))
        self.assertEqual(quote["sections"], ["SUBVERT", "SUBVERTMENU"])
        for prerequisite, candidate, rejected in ((-1, 41, 0), (-2, 9999, 89)):
            self.assertEqual(self.outputs[f"theft-1-41-128-{prerequisite}"], {
                "candidate_id": candidate, "candidates_rejected": rejected, "rng_state_after": 2745024,
            })

    def test_recursive_sharing_and_starting_grant(self):
        grant = self.outputs["datalinks-12-7"]
        self.assertEqual(grant["owner_mask"], 142)
        self.assertEqual(grant["achieved_counts"], [1, 0, 0, 0, 0, 0, 1])
        self.assertEqual(grant["targets"], [-1, 48, 48, 48, 48, 48, -1])
        self.assertEqual(self.outputs["setup-1-0-1-1-0-0"], {
            "achieved_count": 0, "owner_masks": [0, 0, 0], "reached_grant_block_end": True,
        })


if __name__ == "__main__":
    unittest.main()
