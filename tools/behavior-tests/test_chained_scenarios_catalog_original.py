"""Asset-free catalog inventory, repeat bindings, and adapter fingerprint rejection."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from audit import load_references
from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import canonical


ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "chained_scenarios/reference-catalog.json"
MODULES = {
    "chained-scenarios-base-lifecycle": "base_lifecycle_original",
    "chained-scenarios-combat": "combat_chain_original",
    "chained-scenarios-diplomacy-council": "diplomacy_council_original",
    "chained-scenarios-economy": "economy_original",
}


class CatalogTests(unittest.TestCase):
    def test_inventory_and_repeated_case_bindings(self):
        rows = load_references(CATALOG)
        self.assertEqual({row["id"] for row in rows}, set(MODULES))
        for column, pattern in (("cases", "cases/chained-scenarios-*.json"),
                                ("observations", "observations/smacx-gog-2.0-chained-scenarios-*.json")):
            self.assertEqual({row[column] for row in rows},
                             {str(path.relative_to(ROOT)) for path in ROOT.glob(pattern)})
        for row in rows:
            with self.subTest(suite=row["id"]):
                suite, record = (read_json(ROOT / row[column]) for column in ("cases", "observations"))
                outputs = validate_observations(record, suite)
                self.assertGreaterEqual(len(outputs), 200)
                self.assertEqual(len({canonical(c["input"]) for c in suite["cases"]}), len(outputs))
                self.assertEqual(record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
                self.assertEqual(record["repeat"], 2)

    def test_cli_rejects_wrong_digest_before_loading_optional_packages(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            for name in ("pefile", "unicorn"):
                (path / (name + ".py")).write_text("raise AssertionError('unverified executable')")
            exe = path / "unrecognized.exe"
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            for suite, module in MODULES.items():
                with self.subTest(suite=suite):
                    case = read_json(ROOT / "cases" / f"{suite}.json")["cases"][0]
                    proc = subprocess.run(
                        [sys.executable, "-S", "-m", "chained_scenarios." + module, "--exe", str(exe)],
                        input=canonical(dict(version=1, cases=[case])), capture_output=True,
                        text=True, timeout=30, cwd=path,
                        env=dict(os.environ, PYTHONPATH=os.pathsep.join((temp, str(ROOT)))),
                    )
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertEqual(proc.stdout, "")
                    self.assertIn("unsupported executable SHA-256", proc.stderr)


if __name__ == "__main__":
    unittest.main()
