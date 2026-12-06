"""Asset-free regression checks for the Classic tactical strength contract."""
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from classic_smac_combat import strength_original as adapter
from compare import read_json, validate_observations
from generate_classic_smac_ct_strength import suite
from protocol import ProtocolError, canonical, probe_request

HERE = Path(__file__).resolve().parent


class ClassicStrengthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/classic-smac-ct-strength.json")
        cls.record = read_json(HERE / "observations/smac-gog-classic-ct-strength.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_record_and_fixture_coverage(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["functions"][0]["address"], hex(adapter.art.BATTLE[1]))
        self.assertEqual(ref["engine_version"], "2.1.4")
        self.assertEqual(len(self.outputs), 1060)
        for case in self.suite["cases"]:
            adapter.validate(case["algorithm"], case["input"])
            self.assertEqual(set(self.outputs[case["id"]]), {"strengths", "morale", "modifiers", "terrain_label"})

    def test_reject_expansion_equipment_on_either_side(self):
        case = self.suite["cases"][0]
        for side in ("attacker", "defender"):
            for field, value in (("weapon", "resonance_laser"), ("weapon", "resonance_bolt"),
                                 ("armor", "resonance_3"), ("armor", "resonance_8"),
                                 ("abilities", ["dissociative_wave"]), ("abilities", ["soporific_gas"])):
                values = case["input"] | {side: case["input"][side] | {field: value}}
                with self.subTest(side=side, field=field, value=value), self.assertRaises(ProtocolError):
                    adapter.validate(case["algorithm"], values)

    def test_ordered_modifiers(self):
        result = self.outputs["stacked-1253"]
        self.assertEqual(result["strengths"], [1280, 2880])
        self.assertEqual(result["modifiers"]["attacker"], [{"label": "fanatic", "percent": 25}])
        self.assertEqual(result["modifiers"]["defender"], [
            {"label": "tachyon", "percent": 200}, {"label": "sensor", "percent": 25},
            {"label": "jammer", "percent": 50}])

    def test_population_and_planet_controls(self):
        lookup = {canonical(c["input"]): self.outputs[c["id"]] for c in self.suite["cases"]}
        population_pairs = 0
        planet_strengths = set()
        for case in self.suite["cases"]:
            v = case["input"]
            out = self.outputs[case["id"]]
            if case["id"].startswith("base-") and v["base_population"] == 16:
                self.assertEqual(out, lookup[canonical(v | {"base_population": 1})])
                population_pairs += 1
            if case["id"].startswith("planet-"):
                neutral = v | {"defender": v["defender"] | {"planet": 0}}
                self.assertEqual(out, lookup[canonical(neutral)])
                planet_strengths.add(out["strengths"][0])
        self.assertEqual(population_pairs, 108)
        self.assertGreater(len(planet_strengths), 4)

    def test_digest_gate_without_optional_emulator(self):
        request = probe_request({"version": 1, "cases": self.suite["cases"][:1]})
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "terran.exe"
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = subprocess.run(
                [sys.executable, "-S", "-m", "classic_smac_combat.strength_original", "--exe", str(exe)],
                env={**os.environ, "PYTHONPATH": str(HERE)}, input=canonical(request),
                capture_output=True, text=True, timeout=10,
            )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported Classic terran.exe fingerprint", result.stderr)

    def test_expansion_resonance_with_paired_controls(self):
        cases = read_json(HERE / "cases/combat-tactical-strength.json")
        archive = read_json(HERE / "observations/smacx-gog-2.0-combat-tactical-strength.json")
        outputs = validate_observations(archive, cases)
        inputs = {case["id"]: case["input"] for case in cases["cases"]}
        for side, field, control, witnesses, strengths, label in (
                ("attacker", "weapon", "psi-0549", ("psi-0596", "psi-0644"), [960, 512], "resonance_attack"),
                ("defender", "armor", "psi-0513", ("psi-0525", "psi-0537"), [768, 640], "resonance_defense")):
            with self.subTest(side=side):
                self.assertEqual(self.outputs[control], {k: v for k, v in outputs[control].items() if k != "battle_state"})
                self.assertEqual(self.outputs[control]["strengths"], [768, 512])
                for witness in witnesses:
                    self.assertNotIn(witness, self.outputs)
                    values = inputs[witness]
                    self.assertEqual(values | {side: values[side] | {field: "conventional"}}, inputs[control])
                    self.assertEqual(outputs[witness]["strengths"], strengths)
                    self.assertEqual(outputs[witness]["modifiers"][side], [{"label": label, "percent": 25}])

    def test_every_expansion_component_contrast(self):
        cases = read_json(HERE / "cases/combat-tactical-strength.json")
        archive = read_json(HERE / "observations/smacx-gog-2.0-combat-tactical-strength.json")
        expansion = validate_observations(archive, cases)
        controls = {canonical(c["input"]): c["id"] for c in self.suite["cases"]}
        effects = Counter()
        for case in cases["cases"]:
            if case["id"] in self.outputs:
                continue
            values = dict(case["input"])
            for side in ("attacker", "defender"):
                unit = dict(values[side])
                for field in ("weapon", "armor"):
                    if unit[field].startswith("resonance_"):
                        unit[field] = "conventional"
                unit["abilities"] = [ability for ability in unit["abilities"]
                                     if ability not in ("soporific_gas", "dissociative_wave")]
                values[side] = unit
            control = controls.get(canonical(values))
            if control is None:
                self.assertTrue(case["id"].startswith("order-"))
                effects[("unpaired",)] += 1
            else:
                self.assertTrue(case["id"].startswith("psi-"))
                before, after = expansion[control], expansion[case["id"]]
                self.assertEqual(self.outputs[control], {k: v for k, v in before.items() if k != "battle_state"})
                effects[tuple(sorted(k for k in before if before[k] != after[k]))] += 1
        self.assertEqual(effects, {("unpaired",): 64, ("strengths",): 96, ("modifiers", "strengths"): 48})
