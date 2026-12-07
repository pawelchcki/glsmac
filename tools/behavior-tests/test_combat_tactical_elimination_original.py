from pathlib import Path
import unittest

from combat_tactical.elimination import rows, validate
from compare import read_json, validate_observations
from protocol import ProtocolError, canonical

HERE = Path(__file__).resolve().parent


class EliminationTests(unittest.TestCase):
    def test_validate_boundaries(self):
        v = next(rows())
        for change in ({"stage": "foo"}, {"reverse": 0}, {"target": -1}, {"target": 1},
                       {"layout": "none"}, {"profiles": ["native", "combat"]},
                       {"profiles": []}, {"profiles": ["artifact"]}, {"turn": 501}):
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                validate(dict(v, **change))

    def test_compacted_original_rosters_and_wild_credit(self):
        suite = read_json(HERE / "cases/combat-tactical-resolution.json")
        record = read_json(HERE / "observations/smacx-gog-2.0-combat-tactical-resolution.json")
        outputs = validate_observations(record, suite)
        expected = {canonical(v) for v in rows()}
        cases = [c for c in suite["cases"] if c["input"]["stage"] == "elimination"]
        self.assertEqual(len(cases), 222)
        self.assertEqual(expected, {canonical(c["input"]) for c in cases})
        credits = {}
        for case in cases:
            v = case["input"]
            out = outputs[case["id"]]
            validate(v)
            members = len(v["profiles"])
            killed = members if v["operation"] == "stack" else 1
            self.assertEqual(out["counters"][:2], [killed, 0])
            self.assertEqual(out["vehicle_count"], members + 2 - killed)
            self.assertEqual(out["tile_items"], [2, int(killed < members)*2, 2])
            self.assertEqual(sum(sum(row) for row in out["lost"]), killed)
            self.assertEqual(sum(sum(row) for row in out["active"]), out["vehicle_count"])
            victims = out["removal_order"]
            self.assertEqual(len(set(victims)), killed)
            survivors = out["survivors"]
            self.assertEqual([u["original_slot"] for u in survivors],
                             sorted(set(range(members+2)) - set(victims)))
            for slot, u in enumerate(survivors):
                if u["next"] != -1:
                    self.assertEqual(survivors[u["next"]]["previous"], slot)
                if u["previous"] != -1:
                    self.assertEqual(survivors[u["previous"]]["next"], slot)
            if v["operation"] == "stack" and members > 1:
                self.assertEqual(victims, sorted(victims, reverse=v["reverse"]))
            if v["profiles"][0] == "native" and v["operation"] == "stack":
                credits.setdefault(v["turn"], set()).add(out["counters"][2])
        self.assertEqual(credits[0], {20})
        self.assertEqual(credits[330], {140})
