"""Asset-free checks on the Classic battle and survivor handoffs."""

import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256
from classic_smac_chained import combat_original as adapter
from compare import read_json, validate_observations
from generate_classic_smac_chain_cases import generate
from protocol import canonical, probe_request


HERE = Path(__file__).resolve().parent


class ClassicCombatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/classic-smac-chain-combat.json")
        cls.record = read_json(HERE / "observations/smac-gog-classic-chain-combat.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_evidence_binds_full_matrix_and_adapter_sources(self):
        self.assertEqual(self.suite, generate("combat"))
        self.assertEqual(len(self.outputs), 432)
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((ref["engine_version"], ref["pefile_version"]), ("2.1.4", "2024.8.26"))
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertIn("combat_tactical/defender_original.py", ref["source_sha256"])
        self.assertEqual(ref["adapter_sha256"], ref["source_sha256"]["classic_smac_chained/combat_original.py"])
        self.assertEqual(ref["runner_sha256"], ref["source_sha256"]["classic_smac/runtime.py"])
        self.assertEqual(ref["functions"], [
            dict(algorithm=adapter.ALGORITHM, function=name, address=hex(start), end=hex(end))
            for name, start, end in adapter.FUNCTIONS
        ])
        for name, digest in ref["source_sha256"].items():
            self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), digest, name)

    def test_damage_writes_persist_through_compaction_and_recovery(self):
        remapped, healed, promoted = 0, 0, 0
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                steps = self.outputs[case["id"]]["checkpoints"]
                self.assertEqual(tuple(s["step"] for s in steps), adapter.STAGES)
                selection, strength, weights, rounds, promotion, elimination, visit, *levels = steps
                slot = selection["selected"]
                visits = selection["visited"]
                self.assertEqual([v["slot"] for v in visits], [2, 1] if case["input"]["reverse"] else [1, 2])
                self.assertEqual(visits[-1]["leader"], slot)
                self.assertEqual(next(v["strengths"] for v in visits if v["slot"] == slot), strength["raw"])
                prior = [selection["roster"][i]["damage"] for i in (0, slot)]
                attack_weight, defense_weight = weights["damage_weights"]
                for damage in rounds["damage"]:
                    delta = tuple(now - last for now, last in zip(damage, prior))
                    self.assertIn(delta, ((attack_weight, 0), (0, defense_weight)))
                    prior = damage
                before = promotion["roster"]
                self.assertEqual([before[i]["damage"] for i in (0, slot)], prior)
                winner, victim = promotion["survivor"], rounds["casualty"]
                self.assertEqual({winner, victim}, {0, slot})
                promoted += before[winner]["morale"] > selection["roster"][winner]["morale"]
                after = elimination["roster"]
                self.assertEqual({u["design"] for u in after},
                                 {u["design"] for u in before} - {before[victim]["design"]})
                live = visit["slot"]
                remapped += live != winner
                self.assertEqual(after[live]["design"], before[winner]["design"])
                self.assertEqual(after[live]["damage"], before[winner]["damage"])
                self.assertEqual(visit["roster"][1 - live], after[1 - live])
                healed += after[live]["damage"] > visit["roster"][live]["damage"]
                self.assertEqual(visit["roster"][live]["damage"], 0)
                for index, level in enumerate(levels):
                    self.assertEqual((level["slot"], level["level"]), (index, visit["roster"][index]["morale"]))
        self.assertGreater(min(remapped, healed, promoted), 0)

    def test_seed_changes_casualty_and_following_roster(self):
        def chain(seed):
            return self.outputs[f"combat-line-garrison-line-land-d0-r0-m1-s{seed}"]["checkpoints"]

        low, high = chain(3), chain(41)
        self.assertEqual(low[:3], high[:3])
        self.assertEqual((low[3]["casualty"], high[3]["casualty"]), (0, 1))
        self.assertNotEqual(low[5]["roster"], high[5]["roster"])
        self.assertNotEqual(low[6]["roster"], high[6]["roster"])

    def test_fingerprint_checked_without_optional_packages(self):
        request = probe_request({"version": 1, "cases": self.suite["cases"][:1]})
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "terran.exe"
            fake.write_bytes(b"fixture")
            process = subprocess.run([sys.executable, "-S", "-m", "classic_smac_chained.combat_original",
                                      "--exe", str(fake)], cwd=HERE, input=canonical(request),
                                     capture_output=True, text=True)
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(process.stdout, "")
        self.assertIn("unsupported Classic terran.exe fingerprint", process.stderr)


if __name__ == "__main__":
    unittest.main()
