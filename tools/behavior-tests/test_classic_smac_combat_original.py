"""Asset-free integrity, validation and coverage checks for the Classic combat record."""

from collections import Counter
import unittest

from classic_smac import combat
from classic_smac.runtime import EXECUTABLE_SHA256
from compare import read_json, validate_observations
from generate_classic_smac_combat import ROOT, suite
from protocol import ProtocolError, probe_request


class ClassicCombatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-combat.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-combat.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_record_provenance_and_generation(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["engine_version"], "2.1.4")
        cases = probe_request(self.suite)["cases"]
        self.assertEqual(Counter(row["algorithm"] for row in cases), {
            combat.BASIC: 4, combat.TERRAIN: 480, combat.PSI: 676, combat.MORALE: 1039,
        })
        for row in cases:
            combat.validate(row["algorithm"], row["input"])
        for algorithm, functions in combat.FUNCTIONS.items():
            metadata = self.record["reference"]["functions"]
            self.assertEqual(
                [(r["function"], int(r["address"], 16), int(r["end"], 16))
                 for r in metadata if r["algorithm"] == algorithm], list(functions))

    def test_units_swap_and_morale_slot_sequence(self):
        steps = self.outputs["opposed-social-and-faction-morale"]["checkpoints"]
        self.assertEqual([(s["actor"], s["other"], s["kind"]) for s in steps],
                         [(0, 1, "offense"), (1, 0, "defense"), (1, 0, "offense"), (0, 1, "defense")])
        self.assertEqual([s["morale_output"] for s in steps], [[4, -1], [4, 1], [1, 1], [1, 4]])
        self.assertEqual([s["strength"] for s in steps], [640, 112, 448, 160])
        self.assertEqual(self.outputs["different-weapons-armor-and-morale-damaged"],
                         self.outputs["different-weapons-armor-and-morale"])

    def test_terrain_returns_and_pointer_selection(self):
        outcomes = set()
        for row in self.suite["cases"]:
            if row["algorithm"] == combat.TERRAIN:
                output = self.outputs[row["id"]]
                outcomes.add((output["factor_half_units"], output["terrain_label"]))
        self.assertTrue({(2, "rocky"), (2, "unchanged"), (3, "forest"), (4, "fungus")} <= outcomes)
        prefix = "alt3-rock0-fungus-none-infantry-vs-infantry-pholus"
        self.assertEqual(self.outputs[prefix + "1"], {"factor_half_units": 2, "terrain_label": "unchanged"})
        self.assertEqual(self.outputs[prefix + "2"], {"factor_half_units": 4, "terrain_label": "fungus"})

    def test_psi_project_ownership_changes_the_observed_component(self):
        for suffix, pair in {
            "0-0": (12, 8), "1-0": (18, 8), "0-1": (12, 12), "2-2": (12, 8)
        }.items():
            self.assertEqual(self.outputs["psi-projects-5-2-" + suffix],
                             {"weapon_score": pair[0], "armor_score": pair[1]})

    def test_classic_facilities_and_project_matrix(self):
        cases = [row for row in self.suite["cases"] if row["algorithm"] == combat.MORALE]
        subsets = {frozenset(row["input"]["facilities"]) for row in cases
                   if row["id"].startswith("facilities-")}
        self.assertEqual(len(subsets), 2 ** len(combat.FACILITIES))
        self.assertIn(frozenset(combat.FACILITIES), subsets)
        native = [row for row in cases if row["id"].startswith("native-")]
        self.assertEqual(len({tuple(sorted(r["input"]["projects"].items())) for r in native}), 3 ** 6)
        self.assertEqual(self.outputs["facilities-010"]["conventional"], {"air": 2, "land": 0, "sea": 0})
        self.assertEqual(self.outputs["native-728"], {
            "conventional": {"land": 2, "sea": 2, "air": 2}, "native_lifecycle_modifier": 6,
            "breeding_modifier": 4,
        })

    def test_reject_expansion_only_or_malformed_inputs(self):
        def sample(algorithm):
            return next(row["input"] for row in self.suite["cases"] if row["algorithm"] == algorithm)

        units = sample(combat.BASIC)["units"]
        invalid = (
            (combat.BASIC, {"units": [dict(units[0], abilities=["soporific_gas"]), units[1]]}),
            (combat.MORALE, dict(sample(combat.MORALE), projects={"cloudbase_academy": "own"})),
            (combat.MORALE, dict(sample(combat.MORALE), facilities=["brood_pit"])),
            (combat.PSI, dict(sample(combat.PSI), land_psi_defense=0)),
            (combat.TERRAIN, dict(sample(combat.TERRAIN), pholus_owner=True)),
        )
        for algorithm, values in invalid:
            with self.subTest(algorithm=algorithm), self.assertRaises(ProtocolError):
                combat.validate(algorithm, values)
