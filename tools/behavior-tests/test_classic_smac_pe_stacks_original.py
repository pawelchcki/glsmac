"""Verify the Classic transfer chain, design and sensor evidence without original assets."""
from collections import Counter
import unittest

from classic_smac_events.edition_matrix import records
from generate_classic_smac_pe_stacks import generate
from planet_events.stacks_original import SITES


class ClassicStackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.outputs = records("stacks", "classic")

    def test_all_generated_operations(self):
        self.assertEqual(self.cases, generate()["cases"])
        modes = Counter(c["input"].get("mode", c["input"]["operation"]) for c in self.cases)
        self.assertEqual(modes, {"transfer": 876, "sensor": 711, "availability": 760, "site": 516, "design": 793})

    def test_each_transfer_and_every_link(self):
        for case in self.cases:
            d = case["input"]
            if d["operation"] != "transfer":
                continue
            result = self.outputs[case["id"]]
            slot = d["move"]
            remaining = [v for v in d["source"] if v != slot]
            after = ([slot, *remaining], d["destination"]) if d["same_site"] else (remaining, [slot, *d["destination"]])
            with self.subTest(case=case["id"]):
                for phase, chains in (("before", (d["source"], d["destination"])),
                                      ("lifted", (remaining, d["destination"])), ("dropped", after)):
                    state = result[phase]
                    for site, tile, chain in zip(SITES, state["tiles"], chains, strict=True):
                        self.assertEqual(tile["head"], chain[0] if chain else -1)
                        self.assertEqual(bool(tile["items"] & 2), bool(chain))
                        for vehicle, previous, following in zip(chain, [-1, *chain], [*chain[1:], -1]):
                            self.assertEqual(state["vehicles"][vehicle], [*site, following, previous])
                self.assertEqual(result["lifted"]["vehicles"][slot], [-1] * 4)
                self.assertEqual((result["lift_result"], result["drop_result"]), (slot, slot))

    def test_sensor_branch_and_cache_for_every_tile(self):
        for case in self.cases:
            d = case["input"]
            if d["operation"] == "sensor":
                self.assertEqual(self.outputs[case["id"]], {
                    "sensor_source": int(bool(d["items"] & 0x80000000)), "nearest_distance_cache": -1,
                }, case["id"])

    def test_synthetic_components_and_design_availability(self):
        for grade, balance in ((0, 0), (6, 12)):
            query = self.outputs[f"large-grade{grade}-f7-query7"]["stack_query"]
            self.assertEqual((query["owner_count"], query["offense_sum"], query["transport_balance"]), (5, 97, balance))
        self.assertEqual(self.outputs["design-exp0-native14"], {"available": True, "coast_index": None})
