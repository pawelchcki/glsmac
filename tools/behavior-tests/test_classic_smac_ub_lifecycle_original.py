"""Asset-free checks of the Classic base lifecycle fixtures and observations."""

from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from base_lifecycle import capture_original, commerce_original, growth_original
from classic_smac.runtime import EXECUTABLE_SHA256
from classic_smac_units_base.lifecycle import validate_case
from compare import read_json, validate_observations
from generate_classic_smac_ub_lifecycle import suite
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).resolve().parent


class ClassicBaseLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-ub-lifecycle.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-ub-lifecycle.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_inputs_and_record(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(len(self.outputs), 5526)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "e81422b308ca987967b5ee6112b72e06cb2a160bc23c8de20f217d25d210a516")
        seen = set()
        for case in self.suite["cases"]:
            validate_case(case)
            key = (case["algorithm"], fingerprint(case["input"]))
            self.assertNotIn(key, seen)
            seen.add(key)
        self.assertEqual(Counter(c["algorithm"] for c in self.suite["cases"]),
                         {commerce_original.ALGORITHM: 1083, growth_original.ALGORITHM: 3030,
                          capture_original.ALGORITHM: 1413})

    def test_validation(self):
        for topic, algorithm, changes in (
            ("commerce", commerce_original.ALGORITHM, {"planetary_energy_grid_base": 0}),
            ("capture", capture_original.ALGORITHM, {"facilities": [1, 34]}),
            ("capture", capture_original.ALGORITHM, {"faction_techsteal": True}),
            ("growth", growth_original.ALGORITHM, {"population": True}),
        ):
            row = next(c for c in self.suite["cases"] if c["algorithm"] == algorithm)
            with self.subTest(topic=topic, changes=changes), self.assertRaises(ProtocolError):
                validate_case(dict(row, input=dict(row["input"], **changes)))

    def test_fingerprint_gate_without_site_packages(self):
        case = self.suite["cases"][0]
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "terran.exe"
            exe.write_bytes(b"synthetic fingerprint test")
            argv = [sys.executable, "-S", "-m", "classic_smac_units_base.lifecycle", "--exe", str(exe)]
            request = json.dumps(dict(version=1, cases=[case]))
            run = subprocess.run(argv, cwd=ROOT, input=request, capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("unsupported executable SHA-256", run.stderr)
        self.assertEqual(run.stdout, "")

    def test_ranked_partners_and_sanctions(self):
        first = self.outputs["rank-layout0-energy0-base0-convoy0"]
        convoy = self.outputs["rank-layout0-energy0-base0-convoy32"]
        self.assertEqual(first["current_rank"], 2)
        self.assertEqual(first["partner_lookups"], [{"base": 1, "faction": 2}])
        self.assertEqual(convoy, dict(first, energy_intake_after_trade=60))
        self.assertEqual(first["energy_intake_after_trade"], 28)
        embargo = self.outputs["embargo-victim1-sanctions1-0-alien0-gov-1"]
        self.assertEqual(embargo["partner_lookups"], first["partner_lookups"])
        self.assertEqual(embargo["import_energy"], [0] * 7)
        self.assertEqual(embargo["export_energy"], [0] * 7)

    def test_population_refresh_and_starvation(self):
        low = self.outputs["storage-3-0-2-39"]
        high = self.outputs["storage-3-0-2-40"]
        self.assertEqual((low["threshold"], low["population"], low["storage"]), (40, 3, 41))
        self.assertEqual((high["threshold"], high["population"], high["storage"]), (40, 4, -7))
        self.assertEqual(high["events"], [dict(event="growth_recalculation", population=4, storage=0)])
        self.assertEqual(self.outputs["boom-6-0-0-unbuilt-2"]["events"],
                         [dict(event="boom_recalculation", population=5, storage=7)])
        starved = self.outputs["food-1--3-0-0"]
        self.assertEqual((starved["checkpoint"], starved["population"], starved["popup_requests"]),
                         ("base_removal", 0, ["STARVE"]))

    def test_age_pod_and_stockpile_boundaries(self):
        self.assertEqual(self.outputs["mood-3-2-0-0"]["popup_requests"], ["GOLDENAGE"])
        self.assertEqual(self.outputs["mood-3-1-0-1"]["popup_requests"], ["GOLDENAGEOVER"])
        self.assertEqual(self.outputs["stockpile-3-1-1-unbuilt"], {"economy": 19})
        self.assertEqual(self.outputs["pod-1-1--1-0-1"],
                         dict(base_removal_requested=False, population=1, storage=0))
        self.assertEqual(self.outputs["pod-1-2--1-0-1"],
                         dict(base_removal_requested=True, population=0, storage=0))

    def test_capture_balances_and_roster(self):
        at_hq = self.outputs["hq-1000-last-7-51"]
        self.assertEqual([at_hq[k] for k in ("energy_quote", "captor_credits", "defender_credits",
                                               "market_deadline", "market_reserve")],
                         [800, 826, 204, 0, 0])
        removed = self.outputs["classic-population-1-none-11000"]
        survives = self.outputs["classic-population-1-none-10000"]
        self.assertEqual([b["owner"] for b in removed["bases"]], [2, 2, 1])
        self.assertEqual([b["owner"] for b in survives["bases"]], [1, 2, 2, 1])
        self.assertEqual((removed["genome_project_base"], removed["merchant_exchange_base"]), (-2, 2))
        self.assertEqual((survives["genome_project_base"], survives["merchant_exchange_base"]), (0, 3))
        self.assertEqual(survives["bases"][0]["population"], 1)

    def test_seeded_facility_survival_and_ai_technology_award(self):
        facilities = [self.outputs[f"classic-facilities-41-seed-{seed}"]["bases"][0]["facilities"]
                      for seed in range(32)]
        self.assertEqual(len(set(map(tuple, facilities))), 32)
        self.assertEqual(facilities[0], [4, 5, 7, 8, 9, 12, 13, 14, 15, 17, 18, 20, 22,
                                         23, 24, 25, 26, 29, 30, 31, 32, 33])
        for extra, tech, owners, source in ((0, 9999, 0, 0), (1, 77, 6, 2)):
            out = self.outputs[f"classic-award-2-1-{extra}-spoils"]
            self.assertEqual(out["tech_picker"], dict(captor=1, mode=0, source=2))
            self.assertEqual(out["acquisition"], dict(captor=1, selected=tech, source=2,
                                                      tech_77_owners=owners, tech_77_source=source))


if __name__ == "__main__":
    unittest.main()
