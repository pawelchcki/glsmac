"""Asset-free checks of the Classic unit contract, archive and paired input domain."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from classic_smac.runtime import ClassicOracle, EXECUTABLE_SHA256, EXECUTABLE_SIZE
from classic_smac_units_base import units
from compare import read_json, validate_observations
from generate_classic_smac_ub_units import generate
from original import ProbeError
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).parent


class ClassicUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-ub-units.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-ub-units.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_complete_generator_and_recording(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual((ref["executable_sha256"], ref["engine"], ref["engine_version"]),
                         (EXECUTABLE_SHA256, "unicorn", "2.1.4"))
        self.assertEqual(ref["adapter_sha256"], units.source_hashes())
        self.assertEqual(fingerprint(self.record["observations"]),
                         "c877122267de82da6104928ad5800b0889203b49d56d4ab4992aa8504b1119c5")
        for algorithm, functions in units.FUNCTIONS.items():
            recorded = [(r["function"], int(r["address"], 16), int(r["end"], 16))
                        for r in ref["functions"] if r["algorithm"] == algorithm]
            self.assertEqual(recorded, list(functions))
        counts = Counter()
        for case in self.suite["cases"]:
            values = case["input"]
            units.validate(case["algorithm"], values)
            counts[values.get("action") or values["query"]] += 1
        self.assertEqual(counts, {"repair_phase": 775, "monolith": 112, "speed": 558,
                                  "transport": 1152, "cargo": 392, "fuel": 660, "drop": 1522})

    def test_every_expansion_input_is_paired_or_expansion_only(self):
        expansion = [case for topic in ("repair", "mobility")
                     for case in read_json(ROOT / f"cases/units-facilities-{topic}.json")["cases"]]
        shared = []
        excluded = Counter()
        for case in expansion:
            reason = units.expansion_only(case["input"])
            if reason:
                excluded[reason] += 1
                with self.assertRaisesRegex(ProtocolError, reason):
                    units.validate(case["algorithm"], case["input"])
            else:
                shared.append(case)
        self.assertEqual(excluded, {"Battle Ogre": 144, "Brood Pit": 16,
                                    "Cloudbase Academy": 118, "Fuel Nanocells": 128})
        self.assertEqual(shared, self.suite["cases"])

    def test_native_healing_phase_and_monolith_order(self):
        for case in self.suite["cases"]:
            if case["algorithm"] != units.unit_repair.ALGORITHM:
                continue
            row = self.outputs[case["id"]]
            self.assertEqual(row["rival"], {"owner": 2, "damage": 7, "order": 1, "state": 4,
                                          "flags": 4096, "iterations": 2, "moves_spent": 3})
            if case["input"]["action"] == "repair_phase":
                self.assertEqual((row["checkpoint"], row["odp_deployed"]), ("before_message_pump", 0))
        for case_id, damage, order in (
            ("field-r2-d5-s1", 4, 0), ("site-worms-fungus-f0-m0", 7, 1),
            ("site-worms-deep_fungus-f0-m0", 8, 1), ("local-land-command_center-base-r4", 0, 0),
            ("project-land-nano_factory-rival-open", 15, 0), ("project-land-nano_factory-own-open", 0, 0),
        ):
            unit = self.outputs[case_id]["unit"]
            self.assertEqual((unit["damage"], unit["order"]), (damage, order))
        for case_id, checkpoint, damage in (
            ("monolith-land-r4-up0-fresh", "before_upgrade", 0),
            ("monolith-land-r4-up0-critical", "before_unit_skip", 0),
            ("monolith-order-land-s1-mp0", "encounter_exit", 7),
        ):
            row = self.outputs[case_id]
            self.assertEqual((row["checkpoint"], row["unit"]["damage"]), (checkpoint, damage))

    def test_aircraft_checkpoints(self):
        for site in ("base", "airbase", "carrier", "escort", "open"):
            row = self.outputs[f"fuel-ch5-range2-turn1-spent29-{site}"]
            refuels = site in ("base", "airbase", "carrier")
            self.assertEqual(row["order_arrival"], {
                "checkpoint": "refuelled_before_skip" if refuels else "before_home_order",
                "damage": 0, "movement_turns": 0 if refuels else 1, "state_flags": 0,
            })
        for damage, final, checkpoint in ((27, 39, "next_vehicle"), (28, 40, "before_vehicle_destruction")):
            row = self.outputs[f"fuel-damage-ch6-r4-d{damage}"]["turn_upkeep"]
            self.assertEqual((row["damage"], row["checkpoint"]), (final, checkpoint))
        self.assertEqual(self.outputs["fuel-range255-turn255"]["turn_upkeep"]["damage"], 10)

    def test_speed_capacity_and_orbital_controls(self):
        self.assertEqual(self.outputs["speed-elite-d19-psi0-m6-rate3"],
                         {"prototype_subunits": 15, "vehicle_subunits": 18, "vehicle_without_elite_subunits": 15})
        for case_id, key, value in (
            ("cargo-d15-c4-psi0-m6", "vehicle_capacity", 4),
            ("cargo-d15-c4-psi1-m6", "vehicle_capacity", 7),
            ("transport-3-c255-r4-heavy_transport", "design_capacity", 1530),
            ("drop-f7-40x80-t42-o128-eNone", "drop_range", 80),
            ("drop-rule-500-eNone", "drop_range", 500),
            ("drop-rule-500-e7", "drop_range", 64),
        ):
            self.assertEqual(self.outputs[case_id], {key: value})

    def test_input_validation_and_binary_gate(self):
        repair = self.suite["cases"][0]
        for field, invalid in (("damage", 10), ("reactor", True), ("sentry", 1), ("facility", "biology_lab")):
            with self.subTest(field=field), self.assertRaises(ProtocolError):
                units.validate(repair["algorithm"], repair["input"] | {field: invalid})
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "terran.exe"
            executable.write_bytes(bytes(EXECUTABLE_SIZE))
            with patch.dict("sys.modules", {"pefile": None, "unicorn": None}):
                with self.assertRaisesRegex(ProbeError, "fingerprint"):
                    ClassicOracle(executable)


if __name__ == "__main__":
    unittest.main()
