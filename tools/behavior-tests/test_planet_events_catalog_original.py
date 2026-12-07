"""Public integrity checks for the five standalone planetary reference suites."""

from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

from audit import load_references
from combat.trace_runner import source_hash
from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import canonical, fingerprint

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "planet_events/reference-catalog.json"
OBSERVATION_HASHES = {
    "native": "4a94d7d9110a2527c36fa10d5ac3eeffd06bd5d1997ba50647ec0bc1f0340485",
    "climate": "b81a788b578c79aa2a3096f3bce0d38bad016b9290d95cdbc4bb76f92edb8cd9",
    "pods": "c25e4671df982f24a085c76daf5cfa8510b9d1980cfc48993363b18a7c1f624d",
    "rules": "11e5274947451fc0cd45609e40badf73e44224bcc206d957e5a52bc07fa142e9",
    "stacks": "62ff7cfc18e56fd9b2c095ee3039f4898adb27740068b2de7e52a964e4f93ff6",
}


class CatalogTests(unittest.TestCase):
    def test_exact_catalog_and_recorded_observations(self):
        refs = load_references(CATALOG)
        self.assertEqual({row["id"] for row in refs}, {f"planet-events-{k}" for k in OBSERVATION_HASHES})
        for field, pattern in (("cases", "cases/planet-events-*.json"),
                               ("observations", "observations/smacx-gog-2.0-planet-events-*.json")):
            self.assertEqual({r[field] for r in refs}, {p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern)})
        for row in refs:
            topic = row["id"].removeprefix("planet-events-")
            with self.subTest(topic=topic):
                suite = read_json(ROOT / row["cases"])
                record = read_json(ROOT / row["observations"])
                validate_observations(record, suite)
                self.assertEqual(record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
                self.assertEqual(record["repeat"], 2)
                self.assertEqual(fingerprint(record["observations"]), OBSERVATION_HASHES[topic])
                for path in (f"generate_planet_events_{topic}.py", f"test_planet_events_{topic}_original.py",
                             f"planet_events/{topic}_original.py", f"planet_events/{topic}.md"):
                    self.assertTrue((ROOT / path).is_file(), path)

    def test_composed_adapter_provenance(self):
        def metadata(topic):
            return read_json(ROOT / f"observations/smacx-gog-2.0-planet-events-{topic}.json")["reference"]

        paths = ("original.py", "economy/blocks.py", "economy/reference_runner.py",
                 "diplomacy_probe/pricing_original.py", "planet_events/random_events.py", "planet_events/rules_original.py")
        rules = metadata("rules")
        self.assertEqual(rules["source_sha256"], {Path(path).name: source_hash(ROOT / path) for path in paths})
        self.assertEqual(rules["unicorn_version"], "2.1.4")
        stacks = metadata("stacks")
        self.assertEqual(stacks["sources"], {name: source_hash(ROOT / "planet_events" / name)
                                             for name in ("designs.py", "placements.py")})
        self.assertEqual(stacks["adapter_sha256"], source_hash(ROOT / "planet_events/stacks_original.py"))
        self.assertEqual(stacks["runtime_sha256"], source_hash(ROOT / "unicorn_runtime.py"))
        self.assertEqual((stacks["engine_version"], stacks["pefile_version"]), ("2.1.4", "2024.8.26"))

    def test_composed_adapter_cli_checks_sha_before_optional_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            exe = directory / "other.exe"
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            for name in ("pefile", "unicorn"):
                (directory / f"{name}.py").write_text("raise AssertionError('optional import before hash check')\n")
            for topic in ("rules", "stacks"):
                with self.subTest(topic=topic):
                    suite = read_json(ROOT / f"cases/planet-events-{topic}.json")
                    result = subprocess.run(
                        [sys.executable, "-S", "-m", f"planet_events.{topic}_original", "--exe", str(exe)], cwd=tmp,
                        env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(ROOT)))},
                        input=canonical({"version": 1, "cases": suite["cases"][:1]}), text=True,
                        capture_output=True, timeout=30)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("unsupported executable SHA-256:", result.stderr)
                    self.assertNotIn("AssertionError", result.stderr)
                    self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
