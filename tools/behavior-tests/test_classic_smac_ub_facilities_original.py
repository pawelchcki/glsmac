"""Asset-free checks on Classic growth, maintenance, construction and unit quotes."""
from collections import Counter
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from classic_smac_units_base import facilities
from compare import read_json, validate_observations
from generate_classic_smac_ub_facilities import generate
from protocol import ProtocolError, canonical, fingerprint, probe_request

BT = Path(__file__).resolve().parent


class ClassicFacilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(BT / "cases/classic-smac-ub-facilities.json")
        cls.record = read_json(BT / "observations/smac-gog-classic-ub-facilities.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_reproducibility_and_recorded_source(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(len(self.outputs), 3552)
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["engine_version"], "2.1.4")
        self.assertEqual(fingerprint(self.record["observations"]),
                         "9eaa210837eb83a8d1d665449ebcde82697dc46d1ba972cdfab744d2f34594a1")
        self.assertEqual(ref["functions"], [
            dict(algorithm=key, function=name, address=hex(start), end=hex(end))
            for key, ranges in sorted(facilities.FUNCTIONS.items()) for name, start, end in ranges
        ])
        for name, digest in ref["adapter_sha256"].items():
            self.assertEqual(hashlib.sha256((BT / name).read_bytes()).hexdigest(), digest)
        for case in self.suite["cases"]:
            facilities.validate(case["algorithm"], case["input"])

    def test_full_growth_paths_and_signed_boundaries(self):
        rows = [self.outputs[c["id"]] for c in self.suite["cases"]
                if c["algorithm"] == facilities.growth.ALGORITHM]
        self.assertEqual(Counter(row["growth"]["checkpoint"] for row in rows), {
            "surplus_applied": 521, "normal_growth_before_recalculation": 314,
            "hab_limit_before_notice": 239, "boom_before_recalculation": 220,
            "starvation_notice_dispatch": 168, "stagnation_return": 9,
        })
        limited = self.outputs["hab-p7-c0d0-rule0-absent"]
        friendly = self.outputs["hab-p7-c0d0-rule0-own_elsewhere"]
        self.assertEqual((limited["required_facility_id"], limited["population_goal"],
                          limited["growth"]["stock"]), (24, 7, 40))
        self.assertEqual(limited, self.outputs["hab-p7-c0d0-rule0-foreign"])
        self.assertEqual((friendly["required_facility_id"], friendly["population_goal"],
                          friendly["growth"]["recalculation_base_id"]), (0, 9, 1))
        self.assertEqual(self.outputs["storage-p4-stock49-surplus2"]["after_nutrient"],
                         dict(intake=10, consumption=8, stock=49, surplus=2, growth_rating=0))
        for stock, population, result_stock in ((49, 4, 51), (50, 5, 0)):
            growth = self.outputs[f"storage-p4-stock{stock}-surplus2"]["growth"]
            self.assertEqual((growth["population"], growth["stock"]), (population, result_stock))
        self.assertEqual(self.outputs["population-byte-127-stock2000-absent"]["growth"]["population"], -128)
        self.assertEqual(self.outputs["population-byte-127-stock2000-local"]["growth"]["population"], 127)

    def test_maintenance_and_liquidation(self):
        for carry, credits, total in ((0, 39, 8), (1, 38, 9)):
            self.assertEqual(self.outputs[f"single-7-price3-ours-carry{carry}"],
                             dict(carry=not carry, checkpoint="return", credits=credits,
                                  maintenance_total=total, facility_quotes=[3], installed=[7]))
        self.assertEqual(self.outputs["classic-starting-7-ours"]["facility_quotes"], [0])
        self.assertEqual(self.outputs["classic-starting-8-ours"]["facility_quotes"], [3])
        for industry, credits in ((-2, 132), (3, 77)):
            row = self.outputs[f"deficit-d2-stock0-price2-ind{industry}-building0"]
            self.assertEqual((row["checkpoint"], row["credits"], row["installed"]), ("refunded", credits, []))
        kept = self.outputs["deficit-d2-stock0-price2-ind3-building1"]
        self.assertEqual((kept["checkpoint"], kept["credits"], kept["installed"]), ("return", 0, [8]))

    def test_construction_endpoints_and_queue_prefix(self):
        for suffix, available in (("grant-27-command_nexus-own", False), ("grant-27-command_nexus-rival", True),
                                   ("coastal-28-lake-x1", False), ("coastal-28-coast-x1", True),
                                   ("needs-25-24-queued", True), ("needs-25-24-later", False)):
            self.assertEqual(self.outputs["avail-" + suffix],
                             {"checkpoint": "base_rules_return", "available": available})
        for i in range(1, 34):
            for condition in ("unowned", "disabled"):
                self.assertEqual(self.outputs[f"avail-facility{i}-{condition}"],
                                 {"checkpoint": "prerequisite_return", "available": False})

    def test_production_row_flag_and_colony_plan(self):
        for works, rows, flag in ((0, 14, True), (1, 9, False)):
            self.assertEqual(self.outputs[f"custom-0-r1-d2-p0-f0-w{works}"],
                             {"production_rows": rows, "has_prototype_surcharge": flag})
        for owner in range(1, 8):
            for plan, rows in ((0, 3), (8, 4)):
                self.assertEqual(self.outputs[f"classic-slot-{owner}-rows0-plan{plan}"],
                                 {"production_rows": rows, "has_prototype_surcharge": True})

    def test_nonrepresentable_and_malformed_inputs(self):
        cases = {case["id"]: case for case in self.suite["cases"]}
        for case_id, changes in (
            ("fixed-8-rows3-pit0", dict(brood_pit=True)),
            ("empty-base", dict(bonuses=[dict(kind="free_facility", facility=1)])),
            ("avail-facility1-known", dict(facility=34)),
            ("avail-facility1-known", dict(project="cloudbase_academy", host="own")),
            ("avail-facility1-known", dict(alien=True)),
            ("avail-facility1-known", dict(queue=[34], queue_count=1)),
            ("avail-facility1-known", dict(facility=True)),
            ("hab-p7-c0d0-rule0-absent", dict(dome_limit=7)),
        ):
            case = cases[case_id]
            with self.subTest(case=case_id, changes=changes), self.assertRaises(ProtocolError):
                facilities.validate(case["algorithm"], dict(case["input"], **changes))

    def test_adapter_rejects_bad_hash_without_optional_dependencies(self):
        case = self.suite["cases"][0]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "terran.exe"
            with path.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = subprocess.run([sys.executable, "-S", "-m", "classic_smac_units_base.facilities",
                                     "--exe", str(path)], text=True, capture_output=True,
                                    input=canonical(probe_request({"version": 1, "cases": [case]})),
                                    env=dict(os.environ, PYTHONPATH=str(BT)))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported Classic terran.exe fingerprint", result.stderr)
