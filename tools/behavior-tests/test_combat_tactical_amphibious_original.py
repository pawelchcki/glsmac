from collections import Counter
from pathlib import Path
import unittest

from combat_tactical.assault import rows, validate
from compare import read_json, validate_observations
from protocol import ProtocolError, canonical

HERE = Path(__file__).resolve().parent


class AmphibiousTests(unittest.TestCase):
    def test_validate_boundaries(self):
        v = next(rows())
        for change in ({"gate": "attack"}, {"pods": 0}, {"origin_altitude": 8},
                       {"target_altitude": False}, {"source_base": -1}, {"plan": "jet"},
                       {"target_base": None}, {"feedback": "never"}, {"extra": 0}):
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                validate(dict(v, **change))

    def test_native_decisions_and_message_arguments(self):
        suite = read_json(HERE / "cases/combat-tactical-resolution.json")
        record = read_json(HERE / "observations/smacx-gog-2.0-combat-tactical-resolution.json")
        outputs = validate_observations(record, suite)
        cases = [c for c in suite["cases"] if c["input"]["stage"] == "amphibious"]
        self.assertEqual(len(cases), 144)
        self.assertEqual({canonical(v) for v in rows()}, {canonical(c["input"]) for c in cases})
        lookup = {canonical(c["input"]): outputs[c["id"]] for c in cases}
        totals = Counter()
        for case in cases:
            v = case["input"]
            out = lookup[canonical(v)]
            self.assertEqual(out["source_water"], int(v["origin_altitude"] < 3))
            self.assertEqual(out["target_water"], int(v["target_altitude"] < 3))
            self.assertEqual(out["triad"], 0)
            self.assertEqual(out["target_base_slot"], int(v["source_base"]) if v["target_base"] else -1)
            totals[v["gate"], out["decision"]] += 1
            if out["message"] is None:
                self.assertEqual(out["substitution"], "")
            else:
                self.assertEqual((v["feedback"], v["pods"], out["decision"]), ("local", False, "deny"))
                self.assertEqual(out["substitution"], "amphibious_pods")
                expected = "NOTAMPHIB" if v["gate"] == "origin" and not v["source_base"] else "AMPHIBBASE"
                self.assertEqual(out["message"], expected)
                with_pods = lookup[canonical(dict(v, pods=True))]
                self.assertEqual((with_pods["decision"], with_pods["message"]), ("continue", None))
                for feedback in ("quiet", "remote"):
                    disabled = lookup[canonical(dict(v, feedback=feedback))]
                    self.assertEqual((disabled["decision"], disabled["message"]), ("deny", None))
        self.assertEqual(totals, {("origin", "continue"): 84, ("origin", "deny"): 12,
                                  ("destination", "continue"): 30, ("destination", "deny"): 18})
