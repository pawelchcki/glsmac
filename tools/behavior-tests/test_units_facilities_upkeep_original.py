"""Asset-free checks on upkeep quotes, payment carry and liquidation checkpoints."""

import unittest

from protocol import ProtocolError, fingerprint
from units_facilities.evidence import EvidenceMixin
from units_facilities.upkeep_original import validate_case


class FacilityUpkeepTests(EvidenceMixin, unittest.TestCase):
    topic = "upkeep"
    case_count = 1347
    observation_sha256 = "b9cd4f01c002087ef43b873dd4d03e103507842b3b9df175d87d8cdca81682ca"

    def test_refund_and_protected_facilities(self):
        for row in self.suite["cases"]:
            v = row["input"]
            out = self.outputs[row["id"]]
            if "query" in v:
                continue
            installed = [f["id"] for f in v["facilities"]]
            self.assertEqual(len(out["facility_quotes"]), len(installed))
            if out["checkpoint"] == "refunded":
                self.assertEqual(len(installed), len(out["installed"]) + 1)
                self.assertGreaterEqual(v["difficulty"], 2)
            else:
                self.assertEqual(out["checkpoint"], "return")
                self.assertEqual(out["installed"], installed)
        for key, credits, checkpoint, installed in (
            ("d2-stock0-price2-ind-2-building0", 132, "refunded", []),
            ("d2-stock0-price2-ind3-building0", 77, "refunded", []),
            ("d2-stock2-price2-ind3-building0", 0, "return", [8]),
            ("d1-stock0-price2-ind0-building0", 0, "return", [8]),
            ("d2-stock0-price2-ind0-building1", 0, "return", [8]),
        ):
            self.assertEqual(self.outputs["deficit-" + key], {
                "credits": credits, "installed": installed, "checkpoint": checkpoint,
                "carry": False, "facility_quotes": [2], "maintenance_total": 9,
            })

    def test_owner_and_rounding(self):
        for project, initial, charge, carry in (("ours", 0, 1, True), ("ours", 1, 2, False),
                                                 ("foreign", 0, 3, False), ("absent", 1, 3, True)):
            out = self.outputs[f"single-8-price3-{project}-carry{initial}"]
            self.assertEqual(out, {"checkpoint": "return", "credits": 40 - charge,
                                   "carry": carry, "facility_quotes": [3], "installed": [8],
                                   "maintenance_total": 7 + charge})
        self.assertEqual(self.outputs["mixed-1-3-ours-carry0"]["credits"], 37)
        self.assertEqual(self.outputs["mixed-1-3-ours-carry0"]["carry"], True)

    def test_command_center_and_free_facilities(self):
        for case_id, quotes in (
            ("command-d5-r4-price0-absent", [3]), ("command-d5-r1-price0-absent", [1]),
            ("bonus-free_facility-known1-match1-absent-f7", [0, 5]),
            ("bonus-free_facility-known0-match1-absent-f7", [3, 5]),
            ("bonus-starting_facility-known0-match1-absent-f7", [0, 5]),
            ("bonus-starting_facility-known1-match0-absent-f7", [3, 5]),
        ):
            self.assertEqual(self.outputs[case_id]["facility_quotes"], quotes)

    def test_original_upkeep_rows_preserved(self):
        rows = [r for r in self.record["observations"] if "facility_quotes" in r["output"]]
        self.assertEqual(len(rows), 825)
        self.assertEqual(fingerprint(rows), "af4fa41f45efb3f7249507f60435672f45fe82b6ecbbc77b14e9b29dbb003af5")

    def test_availability_technology_returns(self):
        for facility in range(1, 42):
            for prerequisite in ("unowned", "disabled"):
                self.assertEqual(self.outputs[f"avail-facility{facility}-{prerequisite}"],
                                 {"checkpoint": "prerequisite_return", "available": False})
            known = self.outputs[f"avail-facility{facility}-known"]
            self.assertEqual(known["checkpoint"], "base_rules_return")
            self.assertEqual(known, self.outputs[f"avail-facility{facility}-none"])
        self.assertTrue(self.outputs["avail-facility8-known"]["available"])

    def test_availability_base_terrain_and_queue(self):
        for suffix, available in (
            ("facility28-known", False), ("coastal-28-coast-x1", True), ("coastal-28-ocean-x1", True),
            ("coastal-28-lake-x1", False), ("coastal-36-coast-x0", False), ("coastal-36-coast-x1", True),
            ("needs-25-24-installed", True), ("needs-25-24-queued", True), ("needs-25-24-later", False),
            ("needs-25-24-duplicate", False), ("needs-25-24-queued_self", False),
            ("needs-3-26-installed", False), ("needs-3-26-later", True),
            ("edition-40-x1-a0", False), ("edition-40-x1-a1", True),
        ):
            self.assertEqual(self.outputs["avail-" + suffix],
                             {"checkpoint": "base_rules_return", "available": available}, suffix)

    def test_global_projects_control_availability(self):
        for stem, ours, rival in (
            ("4-citizens_defense_force", False, True), ("27-command_nexus", False, True),
            ("28-maritime_control_center", False, True), ("11-virtual_world", False, True),
            ("27-telepathic_matrix", True, True), ("41-cloudbase_academy", True, False),
        ):
            for host, result in (("own", ours), ("rival", rival)):
                self.assertEqual(self.outputs[f"avail-grant-{stem}-{host}"]["available"], result)

    def test_rejects_invalid_availability(self):
        row = next(r for r in self.suite["cases"] if r["input"].get("query") == "availability")
        for changes in ({"facility": 0}, {"facility": 101}, {"host": "own"},
                        {"project": "command_nexus"}, {"site": "lakebed"}, {"queue_count": 1},
                        {"queue": [True]}, {"installed": [2, 1]}, {"installed": [1, 1]},
                        {"expansion": 0}, {"alien": 1}, {"prerequisite": []}, {"query": "other"}):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                validate_case(dict(row, input=row["input"] | changes))

    def test_rejects_malformed_installations(self):
        case = self.suite["cases"][1]
        facility = case["input"]["facilities"][0]
        for key, invalid in (("facilities", [facility, facility]), ("facilities", [facility | {"id": 42}]),
                             ("facilities", [facility | {"upkeep": True}]), ("best_reactor", 0),
                             ("carry", 0), ("owner", 8), ("credits", -1), ("project", {}),
                             ("bonuses", [{"kind": "free_facility", "facility": 0}]),
                             ("bonuses", [{"kind": [], "facility": 8}])):
            with self.subTest(field=key), self.assertRaises(ProtocolError):
                validate_case(dict(case, input=case["input"] | {key: invalid}))
        with self.assertRaises(ProtocolError):
            validate_case(dict(case, algorithm="base.unknown"))
