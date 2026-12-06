"""Asset-free checks for the Classic pod, artifact, rule and event recordings."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256, load_image
from classic_smac_events import pods_rules_original
from classic_smac_events.pods_scope import projection
from compare import read_json, validate_observations
from generate_classic_smac_pe_pods_rules import generate
from original import ProbeError

ROOT = Path(__file__).parent


class PodsRulesOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-pe-pods-rules.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-pe-pods-rules.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generated_inputs_and_provenance(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((ref["engine"], ref["engine_version"]), ("unicorn", "2.1.4"))
        for key, value in pods_rules_original.metadata().items():
            self.assertEqual(ref[key], value)
        expected = Counter(monolith=894, artifact_pod=336, artifact_base=372, artifact_study=320,
                           artifact_leap=1032, calendar=240, score=528, rating=960, market=1133,
                           ballot=622, victory=428, transcending=442, event_clock=211, event_draw=230)
        self.assertEqual(Counter(c["input"].get("query") or c["input"]["operation"]
                                 for c in self.suite["cases"]), expected)
        for case in self.suite["cases"]:
            pods_rules_original.validate(case["algorithm"], case["input"])

    def test_unknown_executable_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            wrong = Path(directory) / "terran.exe"
            wrong.write_bytes(b"synthetic executable fingerprint test")
            with self.assertRaisesRegex(ProbeError, "fingerprint"):
                load_image(wrong)

    def test_artifact_and_monolith_boundaries(self):
        outputs = self.outputs
        self.assertEqual(outputs["monolith-0254"], {"effective_morale": 6, "wants_monolith": False})
        self.assertEqual(outputs["artifact_pod-0100"], {"pod_awards_after": 4, "route": "spawn_call",
                                                        "spawn_arguments": [7, 1, 4, 2]})
        self.assertEqual(outputs["artifact_base-0007"], {"route": "consume_call", "call_vehicle": 0,
                         "mineral_snapshot": 150, "minerals": 150, "previous_item": -69})
        self.assertEqual(outputs["artifact_leap-0525"], {"valid_tech_leap": True})
        self.assertEqual(outputs["artifact_study-0288"], {"award_arguments": [2, 80, 0, 0],
                         "base_flags": None, "player_flags": 276, "seed_after": 29710662})

    def test_rules_and_event_boundaries(self):
        outputs = self.outputs
        self.assertEqual(outputs["calendar-d0-start2100-t400"]["mission_year"], 2500)
        self.assertEqual(outputs["rating-d5-flags1-p1337"], {"rating": 133})
        self.assertEqual(outputs["score-flags4-settings0-life1"]["faction_score"], 2674)
        self.assertEqual(outputs["market-buyer1-owner1-pact"], {"energy_quote": 242253})
        self.assertEqual(outputs["ballot-aliens-2"], {"opposing_weight": 16, "resolution": 1,
                                                      "total_weight": 177, "yes_weight": 161})
        self.assertEqual(outputs["victory-f4-y2399-t100-energy1000-coop0"],
                         {"faction_flags": [0, 0, 0, 262144, 0, 0, 0], "game_state": 4194305, "victory_type": 12})
        self.assertEqual(outputs["transcending-mask2-voice0"], {"ascending": 1, "transcending": [0] * 7})
        self.assertEqual(outputs["event-calendar-0-90-2100"]["checkpoint"], "perihelion_began")
        self.assertEqual(outputs["event-index-seed0"], {"checkpoint": "event_index_drawn",
                         "base_draw": 95, "event_index": 3, "final_seed": 1196435762})
        event_indices = {out["event_index"] for out in outputs.values() if out.get("event_index") is not None}
        self.assertEqual(event_indices, set(range(22)))

    def test_projection_classification_and_shared_outputs(self):
        other = {}
        for topic in ("pods", "rules"):
            suite = read_json(ROOT / f"cases/planet-events-{topic}.json")
            record = read_json(ROOT / f"observations/smacx-gog-2.0-planet-events-{topic}.json")
            other.update(validate_observations(record, suite))
        native_id = "classic-transcending-active-7-item71"
        source_id = "transcending-active-7-item102"
        self.assertEqual(set(self.outputs) - {native_id}, other.keys())
        inputs = {case["id"]: case["input"] for case in self.suite["cases"]}
        native_input = deepcopy(inputs[source_id])
        native_input["bases"][0]["production"] = 71
        self.assertEqual(inputs[native_id], native_input)
        self.assertEqual(self.outputs[native_id], {"ascending": 1, "transcending": [0] * 6 + [1]})
        self.assertEqual(self.outputs[native_id], other[source_id])
        self.assertEqual(self.outputs[source_id], {"ascending": 1, "transcending": [0] * 7})
        counts = Counter((bool(projection(case)), self.outputs[case["id"]] == other[case["id"]])
                         for case in self.suite["cases"] if case["id"] in other)
        self.assertEqual(counts, {(False, True): 6048, (True, True): 1164, (True, False): 535})


if __name__ == "__main__":
    unittest.main()
