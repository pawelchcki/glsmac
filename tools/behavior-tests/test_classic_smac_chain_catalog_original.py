"""Verify the standalone Classic inventory, evidence bindings and executable gate."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from audit import load_references
from classic_smac.runtime import EXECUTABLE_SHA256
from compare import read_json, validate_observations
from generate_classic_smac_chain_cases import PAIRS, generate
from protocol import canonical

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "classic_smac_chained/reference-catalog.json"


class CatalogTests(unittest.TestCase):
    def test_inventory_and_sources(self):
        rows = load_references(CATALOG)
        self.assertEqual(len(rows), len(PAIRS))
        self.assertEqual({row["id"] for row in rows}, {f"classic-smac-chain-{t}" for t in PAIRS})
        for row in rows:
            topic = row["id"].removeprefix("classic-smac-chain-")
            with self.subTest(topic=topic):
                self.assertEqual(row["cases"], f"cases/classic-smac-chain-{topic}.json")
                self.assertEqual(row["observations"], f"observations/smac-gog-classic-chain-{topic}.json")
                path = ROOT / row["cases"]
                self.assertEqual(path.read_text(encoding="utf-8"),
                                 json.dumps(generate(topic), separators=(",", ":"), sort_keys=True) + "\n")
                suite, record = read_json(path), read_json(ROOT / row["observations"])
                validate_observations(record, suite)
                self.assertEqual(record["repeat"], 2)
                ref = record["reference"]
                self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
                self.assertEqual((ref["engine"], ref["engine_version"], ref["pefile_version"]),
                                 ("unicorn", "2.1.4", "2024.8.26"))
                files = {f"classic_smac_chained/{topic}_original.py": ref["adapter_sha256"]}
                if topic == "combat":
                    files["classic_smac/runtime.py"] = ref["runner_sha256"]
                else:
                    files.update({"classic_smac_chained/runtime.py": ref["runner_sha256"],
                                  "base_lifecycle/runtime.py": ref["segment_runtime_sha256"],
                                  "unicorn_runtime.py": ref["runtime_sha256"]})
                for source, digest in [*files.items(), *ref["source_sha256"].items()]:
                    self.assertEqual(hashlib.sha256((ROOT / source).read_bytes()).hexdigest(),
                                     digest, source)

    def test_unknown_executable_rejected_without_emulator_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in ("pefile", "unicorn"):
                (directory / f"{name}.py").write_text("raise AssertionError('unverified executable')")
            exe = directory / "unknown.exe"
            exe.write_bytes(b"synthetic executable fingerprint probe")
            for topic in PAIRS:
                case = generate(topic)["cases"][0]
                with self.subTest(topic=topic):
                    proc = subprocess.run(
                        [sys.executable, "-S", "-m", f"classic_smac_chained.{topic}_original",
                         "--exe", str(exe)], text=True, capture_output=True, timeout=30,
                        input=canonical({"version": 1, "cases": [case]}), cwd=tmp,
                        env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(ROOT)))},
                    )
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(proc.stdout, "")
                    self.assertRegex(proc.stderr, "unsupported (executable SHA-256|Classic terran.exe fingerprint)")
