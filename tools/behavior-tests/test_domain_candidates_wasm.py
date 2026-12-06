"""Mandatory native-vs-WASM parity checks across all 10 clean-room domain candidate adapters.

When REQUIRE_WASM_CANDIDATE_TESTS=1 is set (as in CI hot.yml), missing em++ or
node fails the test instead of skipping so WASM regressions can never pass
unchecked.
"""

import importlib
import os
from pathlib import Path
import shutil
import unittest
from unittest import mock

import compare
import domain_adapters
from trace_catalog import archived_catalogs, catalog_entries


DIRECTORY = Path(__file__).resolve().parent
CASES_PER_ALGORITHM = 12


def _collect_smax_samples_by_module():
    archived = archived_catalogs(DIRECTORY)
    by_alg = {}
    for entry in catalog_entries(DIRECTORY):
        if entry.catalog in archived or "classic" in str(entry.catalog):
            continue
        obs_doc = compare.read_json(DIRECTORY / entry.observations)
        exe = obs_doc.get("reference", {}).get("executable", "")
        if "terran.exe" in exe.lower():
            continue
        cases_doc = compare.read_json(DIRECTORY / entry.cases)
        obs_map = {row["id"]: row["output"] for row in obs_doc["observations"]}
        for case in cases_doc["cases"]:
            alg = case["algorithm"]
            if alg not in domain_adapters.DOMAIN_ADAPTERS:
                continue
            bucket = by_alg.setdefault(alg, [])
            if len(bucket) < CASES_PER_ALGORITHM:
                bucket.append((case, obs_map[case["id"]]))

    by_module = {}
    for module_name in domain_adapters.DOMAIN_ADAPTER_MODULES:
        mod = importlib.import_module(module_name)
        batch = []
        for alg in mod.ALGORITHMS:
            batch.extend(by_alg.get(alg, []))
        by_module[module_name] = batch
    return by_alg, by_module


class DomainCandidatesWasmParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.by_alg, cls.by_module = _collect_smax_samples_by_module()

    def test_every_registered_domain_algorithm_has_smax_samples(self):
        self.assertEqual(set(self.by_alg), set(domain_adapters.DOMAIN_ADAPTERS))
        for alg, pairs in self.by_alg.items():
            with self.subTest(algorithm=alg):
                self.assertGreater(len(pairs), 0)

    def test_all_ten_domain_adapters_match_observations_on_native(self):
        for module_name in domain_adapters.DOMAIN_ADAPTER_MODULES:
            mod = importlib.import_module(module_name)
            pairs = self.by_module[module_name]
            batch = [case for case, _ in pairs]
            with self.subTest(adapter=module_name, cases=len(batch)):
                self.assertGreater(len(batch), 0)
                native_out = mod.run_cases(batch, "native")
                self.assertEqual(len(native_out), len(batch))
                for (case, expected), actual in zip(pairs, native_out):
                    self.assertEqual(
                        actual,
                        expected,
                        f"{module_name} {case['algorithm']} {case['id']}",
                    )

    def test_all_ten_domain_adapters_match_observations_on_wasm_and_native(self):
        emxx = os.environ.get("EMXX", "em++")
        has_emxx = shutil.which(emxx) is not None
        has_node = shutil.which("node") is not None
        require_wasm = os.environ.get("REQUIRE_WASM_CANDIDATE_TESTS") == "1"
        if not (has_emxx and has_node):
            message = f"em++ ({emxx!r}) and node are required for WASM domain candidate parity"
            if require_wasm:
                self.fail(message)
            self.skipTest(message)

        for module_name in domain_adapters.DOMAIN_ADAPTER_MODULES:
            mod = importlib.import_module(module_name)
            pairs = self.by_module[module_name]
            batch = [case for case, _ in pairs]
            with self.subTest(adapter=module_name, cases=len(batch)):
                self.assertGreater(len(batch), 0)
                native_out = mod.run_cases(batch, "native")
                wasm_out = mod.run_cases(batch, "wasm")
                self.assertEqual(len(wasm_out), len(batch))
                self.assertEqual(wasm_out, native_out)
                for (case, expected), actual in zip(pairs, wasm_out):
                    self.assertEqual(
                        actual,
                        expected,
                        f"{module_name} {case['algorithm']} {case['id']}",
                    )

    def test_require_wasm_env_fails_closed_when_toolchain_missing(self):
        with mock.patch.dict(os.environ, {"REQUIRE_WASM_CANDIDATE_TESTS": "1"}):
            with mock.patch.object(shutil, "which", return_value=None):
                with self.assertRaises(AssertionError):
                    self.test_all_ten_domain_adapters_match_observations_on_wasm_and_native()


if __name__ == "__main__":
    unittest.main()
