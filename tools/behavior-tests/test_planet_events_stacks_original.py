"""Validate the recorded vehicle chains, tile state and sensor lookup without assets."""

from collections import Counter
import json
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from generate_planet_events_stacks import generate
from planet_events.stacks_original import SITES, validate_case
from protocol import ProtocolError, canonical

ROOT = Path(__file__).resolve().parent


class StackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/planet-events-stacks.json")
        record = read_json(ROOT / "observations/smacx-gog-2.0-planet-events-stacks.json")
        cls.observed = validate_observations(record, cls.suite)

    def test_generated_and_validated_inputs(self):
        path = ROOT / "cases/planet-events-stacks.json"
        self.assertEqual(path.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        fixtures = [validate_case(c) for c in self.suite["cases"]]
        self.assertEqual(len(set(map(canonical, fixtures))), len(fixtures))
        counts = Counter(d["operation"] for d in fixtures)
        self.assertEqual((counts["transfer"], counts["sensor"]), (876, 711))

    def test_every_link_and_lookup_at_each_checkpoint(self):
        for row in self.suite["cases"]:
            if row["input"]["operation"] != "transfer":
                continue
            d = row["input"]
            out = self.observed[row["id"]]
            slot = d["move"]
            with self.subTest(case=row["id"]):
                self.assertEqual((out["lift_result"], out["drop_result"]), (slot, slot))
                self.assertEqual(out["lifted"]["vehicles"][slot], [-1] * 4)
                self.assertEqual(out["lifted"]["lifted_origin"], list(SITES[0]))
                self.assertEqual(out["lifted"]["lifted_id"], slot)
                self.assertEqual(out["dropped"]["lifted_id"], -1)
                for phase in ("before", "lifted", "dropped"):
                    state = out[phase]
                    seen = set()
                    for (x, y), tile in zip(SITES, state["tiles"], strict=True):
                        previous, index = -1, tile["head"]
                        self.assertEqual(bool(tile["items"] & 2), index != -1)
                        while index != -1:
                            self.assertIn(index, range(len(d["units"])))
                            self.assertNotIn(index, seen)
                            seen.add(index)
                            vx, vy, following, preceding = state["vehicles"][index]
                            self.assertEqual((vx, vy, preceding), (x, y, previous))
                            previous, index = index, following
                    expected = set(range(len(d["units"])))
                    if phase == "lifted":
                        expected.remove(slot)
                    self.assertEqual(seen, expected)
                dest = 0 if d["same_site"] else 1
                self.assertEqual(out["dropped"]["tiles"][dest]["head"], slot)

    def test_signed_components_and_ownership_filter(self):
        query = self.observed["large-grade6-f7-query7"]["stack_query"]
        self.assertEqual(query, {"air": 1, "armor_sum": 7, "artillery_bit": 5, "clean_reactor_bit": 2,
                                 "cost_sum": 112, "encryption_bit": 0, "land": 2, "missile_count": 1,
                                 "offense_sum": 97, "owner_count": 5, "sea": 2, "transport_balance": 12})
        self.assertEqual(set(self.observed["large-grade6-f7-query0"]["stack_query"].values()), {0})
        native = self.observed["singleton-owner7-design1-items1"]
        self.assertEqual((native["stack_query"]["offense_sum"], native["stack_query"]["armor_sum"]), (-1, -1))
        self.assertEqual(native["dropped"]["tiles"][1], {"head": 0, "items": 1048579, "occupant_byte": 175})

    def test_sensor_source_cache_and_ties(self):
        for key, distance, result in (("empty-items0", -1, 0), ("empty-items80000000", -1, 1),
                                       ("grid-2-2-flat0-base0-facility1", 2, 2),
                                       ("tie-0-0-fac1-reverse0-items0", 1, 0),
                                       ("tie-0-0-fac1-reverse1-items0", 1, 2)):
            self.assertEqual(self.observed["sensor-" + key], {"nearest_distance_cache": distance, "sensor_source": result})

    def test_invalid_links_and_tiles(self):
        transfer = next(c for c in self.suite["cases"] if c["input"]["operation"] == "transfer")
        sensor = next(c for c in self.suite["cases"] if c["input"]["operation"] == "sensor")
        for sample, changes in ((transfer, {"source": []}), (transfer, {"source": [0, 0]}),
                                (transfer, {"move": True}), (transfer, {"move": 8}),
                                (transfer, {"source_items": 2}), (transfer, {"source": [False]}),
                                (sensor, {"x": 1, "y": 2}), (sensor, {"items": -1}),
                                (sensor, {"bases": [{"x": 1, "y": 3, "survey": True}] * 2})):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                validate_case(sample | {"input": sample["input"] | changes})


if __name__ == "__main__":
    unittest.main()
