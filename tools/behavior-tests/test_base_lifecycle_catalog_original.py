"""Asset-free registration and provenance checks for the standalone catalog."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from audit import load_references
from base_lifecycle import runtime
from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import canonical, fingerprint
import unicorn_runtime


HERE = Path(__file__).resolve().parent
CATALOG = HERE / "base_lifecycle/reference-catalog.json"
TOPICS = ("satellites", "specialists", "commerce", "capture", "growth")


def load_evidence(topic):
    suite = read_json(HERE / f"cases/base-lifecycle-{topic}.json")
    record = read_json(HERE / f"observations/smacx-gog-2.0-base-lifecycle-{topic}.json")
    return suite, record, validate_observations(record, suite)


def check_matrix(test, topic, adapter, generator, case_digest, output_digest):
    test.assertEqual(test.suite, generator())
    generated = json.dumps(generator(), separators=(",", ":"), sort_keys=True) + "\n"
    test.assertEqual((HERE / f"cases/base-lifecycle-{topic}.json").read_text(), generated)
    test.assertEqual(test.record["suite_sha256"], case_digest)
    test.assertEqual(fingerprint(test.record["observations"]), output_digest)
    test.assertEqual(test.record["repeat"], 2)
    ref = test.record["reference"]
    test.assertEqual((ref["executable_sha256"], ref["contract"], ref["engine"],
                      ref["engine_version"], ref["pefile_version"]),
                     (EXECUTABLE_SHA256, adapter.ALGORITHM, "unicorn", "2.1.4", "2024.8.26"))
    for key, module in (("adapter_sha256", adapter), ("runner_sha256", runtime),
                        ("runtime_sha256", unicorn_runtime)):
        test.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())
    cases = test.suite["cases"]
    test.assertEqual(len({canonical(case["input"]) for case in cases}), len(cases))
    for case in cases:
        adapter.validate_case(case)


class CatalogTests(unittest.TestCase):
    def test_exactly_one_entry_per_suite_and_recording(self):
        rows = load_references(CATALOG)
        self.assertEqual({row["id"] for row in rows}, {f"base-lifecycle-{t}" for t in TOPICS})
        for column, directory, pattern in (("cases", "cases", "base-lifecycle-*.json"),
                ("observations", "observations", "smacx-gog-2.0-base-lifecycle-*.json")):
            self.assertEqual({row[column] for row in rows}, {
                str(path.relative_to(HERE)) for path in (HERE / directory).glob(pattern)
            })
        for row in rows:
            self.assertEqual(row["cases"], f"cases/{row['id']}.json")
            self.assertEqual(row["observations"], f"observations/smacx-gog-2.0-{row['id']}.json")

    def test_all_five_clis_check_the_digest_before_optional_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in ("pefile", "unicorn"):
                (directory / (name + ".py")).write_text("raise AssertionError('early optional import')")
            exe = directory / "wrong.exe"
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            env = dict(os.environ, PYTHONPATH=os.pathsep.join((tmp, str(HERE))))
            for topic in TOPICS:
                with self.subTest(topic=topic):
                    cases = read_json(HERE / f"cases/base-lifecycle-{topic}.json")["cases"][:1]
                    result = subprocess.run(
                        [sys.executable, "-S", "-m", f"base_lifecycle.{topic}_original", "--exe", str(exe)],
                        cwd=tmp, env=env, input=canonical(dict(version=1, cases=cases)),
                        text=True, capture_output=True, timeout=30)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("unsupported executable SHA-256", result.stderr)
