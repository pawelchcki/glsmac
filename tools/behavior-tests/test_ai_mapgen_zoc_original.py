"""Asset-free checks of recorded zone of control, visibility, pacts and map boundaries."""

from copy import deepcopy
import unittest

from ai_mapgen import zoc_original as adapter
from ai_mapgen.checks import SuiteChecks
from generate_ai_mapgen_zoc import generate
from protocol import ProtocolError


class ZoneOfControlTests(SuiteChecks, unittest.TestCase):
    topic = "zoc"
    adapter = adapter
    generate = staticmethod(generate)
    count = 1425
    input_hash = "9fbc57b7d1628f7e48a538a63e338c9c5104692de1d16c32f5432ff952c03695"
    output_hash = "0aff117dc05e8574dc6810e7f7a858637b9eecf8e788da0a284c1d8148f75abc"
    file_hash = "7b8358a25674b8ac7e481f2519e6ee19d93544ace2af3bd5d1c97aa3c74d58ca"

    def test_owner_codes_and_query_base(self):
        for case in self.suite["cases"]:
            data = case["input"]
            out = self.outputs[case["id"]]
            self.assertEqual(set(out), {name for name, *_ in adapter.FUNCTIONS})
            self.assertTrue(all(type(v) is int for v in out.values()))
            eligible = {1 + tile["owner"] for tile in data["occupants"]
                        if tile["owner"] != data["observer"] and data["relations"][tile["owner"]] != "pact"}
            with self.subTest(case=case["id"]):
                self.assertLessEqual(set(out.values()), eligible | {0})
                if data["base_owner"] is None:
                    self.assertEqual(out["zoc_move"], out["zoc_sea"])
                else:
                    self.assertEqual(out["zoc_move"], 0)

    def test_direction_ties_pacts_and_visibility(self):
        for name, expected in (
            ("ring-0-f0-none-base", (1, 0, 0, 0)),
            ("ring-0-f2-treaty-vehicle", (3, 3, 3, 3)), ("ring-0-f2-pact-both", (0, 0, 0, 0)),
            ("pair-0-1-owners26-base0", (3, 7, 3, 3)), ("pair-0-1-owners62-base0", (7, 7, 7, 7)),
            ("visibility-f1-mp1-baseNone-h33-s0", (5, 5, 0, 0)),
            ("visibility-f1-mp1-baseNone-h33-s4", (5, 5, 5, 5)),
            ("visibility-f1-mp0-baseNone-h33-s3", (5, 5, 0, 0)),
            ("visibility-f1-mp0-base6-h33-s0", (5, 5, 5, 0)),
            ("visibility-f7-mp0-base0-h23-s2", (5, 5, 0, 0)),
            ("edge-0-flat0-alt33", (8, 8, 8, 8)), ("edge-0-flat1-alt33", (0, 0, 0, 0)),
            ("edge-4-flat0-alt33", (0, 0, 0, 0)),
        ):
            with self.subTest(case=name):
                self.assertEqual(tuple(self.outputs[name][key] for key in
                                       ("zoc_any", "zoc_veh", "zoc_sea", "zoc_move")), expected)

    def test_rejects_malformed_fixtures(self):
        case = next(row for row in self.suite["cases"] if row["id"] == "ring-0-f2-treaty-vehicle")
        for area, key, value in (
            ("query", "relations", ["pact"]), ("query", "relations", [None] * 8),
            ("query", "relations", ["alliance"] * 8), ("query", "base_owner", -1),
            ("query", "observer", True), ("query", "altitude", 8), ("query", "at", [2, 1]),
            ("query", "at", [12, 0]), ("query", "multiplayer", 1), ("query", "flat", 0),
            ("tile", "at", case["input"]["at"]), ("tile", "owner", 8), ("tile", "stack", []),
            ("tile", "base", 0), ("tile", "stack", [{}] * 4),
            ("unit", "visible_to", 256), ("unit", "invisible", 0), ("unit", "unknown", 3),
        ):
            with self.subTest(area=area, key=key, value=value):
                row = deepcopy(case)
                data = row["input"]
                tile = data["occupants"][0]
                {"query": data, "tile": tile, "unit": tile["stack"][0]}[area][key] = value
                with self.assertRaises(ProtocolError):
                    adapter.validate_case(row)
        row = deepcopy(case)
        row["input"]["occupants"] *= 2
        with self.assertRaises(ProtocolError):
            adapter.validate_case(row)
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(row, algorithm="unrelated"))
