"""Asset-free integrity, coverage and boundary checks for Classic native ecology."""

from collections import Counter
from pathlib import Path
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256, load_image
from classic_smac_events.ecology_scope import projection
from combat.trace_runner import source_hash
from compare import read_json, validate_observations
from generate_classic_smac_pe_ecology import generate
from original import ProbeError
from protocol import fingerprint


ROOT = Path(__file__).resolve().parent


class ClassicEcology(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-pe-ecology.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-pe-ecology.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_paired_inputs_regenerate(self):
        self.assertEqual(generate(), self.suite)
        peers = [case for topic in ("native", "climate")
                 for case in read_json(ROOT / f"cases/planet-events-{topic}.json")["cases"]]
        self.assertEqual(peers, self.suite["cases"])
        self.assertEqual(Counter(c["input"].get("operation", "capture") for c in peers), {
            "capture": 1720, "warming": 1008, "bloom_gate": 560, "pearls": 536,
            "shoreline": 328, "spawn": 306, "schedule": 280, "council": 126,
        })

    def test_edition_specific_inputs(self):
        projected = [case for case in self.suite["cases"] if projection(case)]
        self.assertEqual(len(projected), 764)
        common_spawns = [case for case in self.suite["cases"]
                         if case["input"].get("operation") == "spawn" and not projection(case)]
        self.assertEqual(len(common_spawns), 30)
        self.assertTrue(all(case["input"]["expansion"] == 0 for case in common_spawns))

    def test_repeat_and_provenance(self):
        ref = self.record["reference"]
        self.assertEqual(2, self.record["repeat"])
        self.assertEqual(fingerprint(self.record["observations"]),
                         "a6498cf1a066f7b93c1a89b8676bc32e1dda75e55693703e0883de46415e0bdb")
        self.assertEqual(EXECUTABLE_SHA256, ref["executable_sha256"])
        self.assertEqual(("unicorn", "2.1.4"), (ref["engine"], ref["engine_version"]))
        self.assertIn("classic_smac_events/ecology_original.py", ref["sources"])
        for path, digest in ref["sources"].items():
            self.assertEqual(source_hash(ROOT / path), digest, path)
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "terran.exe"
            path.write_bytes(b"fixture")
            with self.assertRaisesRegex(ProbeError, "fingerprint"):
                load_image(path)

    def test_capture_gates_and_rng(self):
        checkpoints = Counter(o["checkpoint"] for o in self.outputs.values() if "checkpoint" in o)
        self.assertEqual(checkpoints, {"stack_transferred": 549, "capture_failed": 615, "agitated": 196,
                                     "ordinary_combat": 234, "alternate_combat": 126})
        capture = self.outputs["odds-s0-p3-n5"]
        self.assertEqual((capture["checkpoint"], capture["random_draws"]), ("stack_transferred", [38, 7719]))
        for triad in (0, 1):
            control = self.outputs[f"gate-unit19-o0-tr{triad}-p1-m2"]
            self.assertEqual((control["checkpoint"], control["random_draws"], control["targets"][0]["flags"]),
                             ("capture_failed", [41], 8192))

    def test_spawn_shoreline_and_credits(self):
        self.assertEqual(self.outputs["spawn-r1-b1-f0-o0"],
                         {"pool_result": "reserved", "random_draw_used": False, "vehicle_count": 2048,
                          "requested": {"owner": 0, "prototype": 8, "x": 3, "y": 3}})
        self.assertEqual(self.outputs["shoreline-band3-c0-s-5"]["visible_items"], [65536] * 7)
        self.assertEqual(self.outputs["pearls-unit8-t45-flag0-s0"], {"credits": 37, "lifecycle": 1, "tally": 20})
        self.assertEqual(self.outputs["schedule-p1-s0-t5-d0"]["pending"], 0)


if __name__ == "__main__":
    unittest.main()
