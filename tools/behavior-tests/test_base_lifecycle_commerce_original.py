"""Asset-free integrity, validation and boundary witnesses for ranked commerce."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from base_lifecycle import commerce_original as adapter, runtime
from compare import read_json, validate_observations
from generate_base_lifecycle_commerce import generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import canonical, fingerprint, ProtocolError
import unicorn_runtime


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/base-lifecycle-commerce.json"
RECORD = ROOT / "observations/smacx-gog-2.0-base-lifecycle-commerce.json"


class CommerceOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generator_and_unique_valid_inputs(self):
        for _ in range(2):
            self.assertEqual(CASES.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        inputs = {canonical(adapter.validate_case(c)) for c in self.suite["cases"]}
        self.assertEqual(len(inputs), 1173)
        self.assertEqual(len(self.outputs), len(inputs))

    def test_evidence_and_dependency_bindings(self):
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((ref["contract"], ref["engine"], ref["engine_version"], ref["pefile_version"]),
                         (adapter.ALGORITHM, "unicorn", "2.1.4", "2024.8.26"))
        self.assertEqual(self.record["suite_sha256"],
                         "55e54e570aab639301b15a0d1bac1a93cd91b52517e18549d1e6cb9c8ef6abd0")
        self.assertEqual(fingerprint(self.record["observations"]),
                         "5614da3fb79528ef58bd9fc4042cabf49082c493adae22e7587de88a56af8a34")
        for key, module in (("adapter_sha256", adapter), ("runner_sha256", runtime),
                            ("runtime_sha256", unicorn_runtime)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_digest_checked_before_optional_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in ("pefile", "unicorn"):
                (directory / f"{name}.py").write_text("raise AssertionError('optional import before SHA check')")
            exe = directory / "wrong.exe"
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = subprocess.run(
                [sys.executable, "-S", "-m", adapter.__name__, "--exe", str(exe)], cwd=tmp,
                env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(ROOT)))},
                input=canonical(dict(version=1, cases=self.suite["cases"][:1])),
                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsupported executable SHA-256", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_rejects_malformed_ranges_ambiguous_slots_and_relations(self):
        baseline = self.suite["cases"][0]
        self.assertRaises(ProtocolError, adapter.validate_case, dict(baseline, algorithm="other.v1"))
        changes = [
            (["current_base"], 2), (["bases"], []), (["bases", 0], [1]),
            (["bases", 0, 0], 3), (["bases", 1, 1], True), (["bases", 0, 1], 2049),
            (["factions", 0, "rule_commerce"], -1), (["factions", 1, "slot"], 1),
            (["factions", 1, "sanction_turns"], -1), (["factions", 0, "pending_economy"], 9),
            (["factions", 0, "owned_commerce_techs"], 4), (["factions", 0, "alien"], 0),
            (["relations", 0, "peer"], 1), (["relations", 0, "peer"], 4),
            (["relations", 0, "forward"], "allied"), (["relations", 0, "reverse"], []),
            (["relations", 0, "atrocity_victim"], 1),
            (["relations"], baseline["input"]["relations"] * 2),
            (["empath_guild_base"], 2), (["planetary_energy_grid_base"], -2),
            (["trade_passes"], True), (["governor"], 8), (["convoy_energy"], -1),
            (["unknown_key"], 0),
        ]
        for path, value in changes:
            with self.subTest(path=path, value=value):
                row = deepcopy(baseline)
                item = row["input"]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = value
                self.assertRaises(ProtocolError, adapter.validate_case, row)

    def test_directed_relations_governor_pact_and_sanctions(self):
        for key, imports, exports, looked_up in [
            ("baseline", 1, 1, True), ("diplo-vendetta-truce-gov1-votes10", 0, 0, False),
            ("diplo-pact_bit_only-none-gov-1-votes00", 0, 0, False),
            ("diplo-pact_bit_only-treaty-gov-1-votes00", 2, 2, True),
            ("diplo-truce-treaty-gov1-votes10", 3, 2, True),
            ("diplo-pact-pact-gov1-votes10", 5, 4, True),
            ("diplo-pact-pact-gov2-votes10", 4, 5, True),
            ("diplo-pact-pact-gov2-votes22", 2, 3, True),
            ("embargo-victim1-sanctions0-0-alien0-gov-1", 2, 2, True),
            ("embargo-victim1-sanctions1-0-alien0-gov-1", 0, 0, True),
            ("embargo-victim1-sanctions0-1-alien0-gov-1", 0, 0, True),
            ("embargo-victim1-sanctions0-0-alien2-gov-1", 0, 0, True),
        ]:
            with self.subTest(key=key):
                out = self.outputs[key]
                self.assertEqual((out["import_energy"][1], out["export_energy"][1]), (imports, exports))
                self.assertEqual(out["partner_lookups"], [{"faction": 2, "base": 1}] if looked_up else [])

    def test_lookup_order_tie_breaks_convoy_separation_and_missing_rank(self):
        for current, rank, partner in ((0, 2, 1), (2, 1, 3), (4, 0, 5)):
            for convoy in (0, 32):
                out = self.outputs[f"rank-layout0-energy0-base{current}-convoy{convoy}"]
                self.assertEqual(out["current_rank"], rank)
                self.assertEqual(out["partner_lookups"], [{"faction": 2, "base": partner}])
                self.assertEqual(out["energy_intake_after_trade"], 28 + convoy)
        absent = self.outputs["rank-layout2-energy0-base0-convoy0"]
        self.assertEqual(absent["current_rank"], 3)
        self.assertEqual(absent["partner_lookups"], [{"faction": 2, "base": -1}])
        multi = self.outputs["roster-source7-missing1-round1"]
        self.assertEqual([(r["faction"], r["base"]) for r in multi["partner_lookups"]],
                         [(2, -1), (3, 8), (4, -1), (5, 7), (6, -1)])
        self.assertEqual(multi["import_energy"], [0, 0, 6, 0, 6, 0, 0])
        self.assertEqual(multi["export_energy"], [0, 0, 4, 0, 4, 0, 0])

    def test_technology_economy_rounding_and_project_controls(self):
        for economy, rating in ((2, 6), (3, 7), (4, 8), (5, 9), (6, 9)):
            self.assertEqual(self.outputs[f"rating-rule3-econ{economy}-available3-owned3"]
                             ["effective_commerce"][:2], [rating, 2])
        for total, imported in ((0, 0), (8, 0), (9, 1), (33, 1), (63, 2), (129, 4), (4096, 128)):
            self.assertEqual(self.outputs[f"round-sum{total}-pact-gov-1"]["import_energy"][1], imported)
        for guild in (-1, 0, 1):
            for grid in (-1, 0, 1):
                if (guild, grid) != (-1, -1):
                    self.assertEqual(self.outputs[f"projects-guild{guild}-grid{grid}-gov-1"], self.outputs["baseline"])

    def test_output_shapes_and_base_accounting_for_every_fixture(self):
        for case in self.suite["cases"]:
            data = case["input"]
            owner, energy = data["bases"][data["current_base"]]
            out = self.outputs[case["id"]]
            self.assertEqual(set(out), {"current_rank", "partner_lookups", "effective_commerce",
                                       "import_energy", "export_energy", "energy_intake_after_trade"})
            for field in ("effective_commerce", "import_energy", "export_energy"):
                self.assertEqual(len(out[field]), 7)
                self.assertTrue(all(type(value) is int and value >= 0 for value in out[field]))
            self.assertEqual(out["import_energy"][owner - 1], 0)
            self.assertEqual(out["export_energy"][owner - 1], 0)
            self.assertEqual(out["energy_intake_after_trade"],
                             energy + data["convoy_energy"] + sum(out["import_energy"]))


if __name__ == "__main__":
    unittest.main()
