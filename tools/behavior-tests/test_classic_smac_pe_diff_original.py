"""Recompute the complete edition comparison from public inputs and recorded outputs."""
from collections import Counter
import hashlib
from pathlib import Path
import tempfile
import unittest

from audit import load_references
from base_lifecycle import runtime
from classic_smac_events import diplomacy_council, diplomacy_council_original, edition_matrix as editions, stacks_original
from compare import read_json
from protocol import ProtocolError, canonical, fingerprint
import unicorn_runtime


ROOT = Path(__file__).resolve().parent
UNPAIRED = "classic-transcending-active-7-item71"
# These bind the full ordered changes, including every differing nested field.
MATRIX_DIGESTS = {
    "ecology": "f0cfc3a78da1e95720698dbdcfccc7672cfe5943cecd7452e5e040b521669eb1",
    "pods-rules": "716ddf06b0cb9666b7fe2526872fc1a76813a455e792de88edfe5ee8be6f9c69",
    "stacks": "5758a2e4e1fd6abc5a1cfe0f09fca0f7558ac9fe234598d433c12d0d9e2a166b",
    "diplomacy": "92956bac65648bff6f4f44c4f3a88456537df782daa4ced6eed0f76cc9e3b773",
    "diplomacy-council": "72323b8dc4ca8b7b08379ae42d55e61fffc757b25dc729032ac9e5d429c1228e",
}
# Each count includes both like-for-like fixtures and explicit edition projections.
PEER_COUNTS = {
    "planet-events-native": (1720, 2), "planet-events-climate": (3144, 88),
    "planet-events-pods": (2954, 150), "planet-events-rules": (4793, 385),
    "planet-events-stacks": (3656, 629), "diplomacy-deep-treaty": (2626, 40),
    "diplomacy-deep-trade": (2252, 0), "diplomacy-deep-probe": (1409, 391),
    "diplomacy-deep-acquisition": (1413, 12), "diplomacy-deep-council": (2824, 2),
}


class EditionDiffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {topic: list(editions.matrix(topic)) for topic in editions.PEERS}

    def test_every_case_id_and_typed_input_in_both_editions(self):
        found_peers = {path.stem for prefix in ("planet-events", "diplomacy-deep")
                       for path in (ROOT / "cases").glob(prefix + "-*.json")}
        self.assertEqual(found_peers, set(PEER_COUNTS))
        checked = Counter()
        for topic, rows in self.rows.items():
            self.assertEqual(fingerprint(rows), MATRIX_DIGESTS[topic])
            classic, left = editions.records(topic, "classic")
            indexed = {row["id"]: row for row in rows}
            self.assertCountEqual([row["id"] for row in rows], left)
            fixtures = {case["id"]: case for case in classic}
            for peer in editions.PEERS[topic]:
                cases, right = editions.records(peer, "smax")
                different = 0
                for case in cases:
                    identity = case["id"]
                    row = indexed[identity]
                    self.assertEqual(canonical(case), canonical(fixtures[identity]))
                    actual_change = canonical(left[identity]) != canonical(right[identity])
                    self.assertEqual((row["source"], row["status"], bool(row["differences"])),
                                     (peer, "different" if actual_change else "equal", actual_change))
                    self.assertEqual(row["scope"] == "projection", bool(row["reasons"]))
                    different += actual_change
                self.assertEqual((len(cases), different), PEER_COUNTS[peer])
                checked[peer] += 1
        self.assertEqual(checked, dict.fromkeys(found_peers, 1))
        only = [r["id"] for rows in self.rows.values() for r in rows if r["status"].endswith(" only")]
        self.assertEqual(only, [UNPAIRED])

    def test_catalog_registers_all_five_and_document_totals_are_current(self):
        refs = load_references(ROOT / "classic_smac_events/reference-catalog.json")
        self.assertEqual({r["id"] for r in refs}, {"classic-smac-pe-" + t for t in editions.PEERS})
        for column, pattern in (("cases", "cases/classic-smac-pe-*.json"),
                                ("observations", "observations/smac-gog-classic-pe-*.json")):
            self.assertEqual({r[column] for r in refs}, {p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern)})
        all_rows = [r for rows in self.rows.values() for r in rows]
        totals = Counter((r.get("scope"), r["status"]) for r in all_rows)
        self.assertEqual(totals, {("shared", "equal"): 21752, ("shared", "different"): 15,
                                  ("projection", "equal"): 3340, ("projection", "different"): 1684,
                                  (None, "Classic only"): 1})
        self.assertIn(editions.summary(all_rows), (ROOT / "classic_smac_events/edition-diff-pe.md").read_text())

    def test_equal_ids_do_not_hide_input_or_output_type_changes(self):
        case = {"id": "test", "algorithm": "fixture.v1", "input": {"operation": "transfer", "tile": [0, 1]}}
        left = (case, {"value": 0})
        for tiles in ([False, 1], [1, 0]):
            other = case | {"input": dict(case["input"], tile=tiles)}
            with self.assertRaisesRegex(ProtocolError, "input mismatch"):
                editions.compare_pair("stacks", left, (other, left[1]))
        self.assertEqual(editions.compare_pair("stacks", left, (case, {"value": False}))["differences"],
                         [{"path": '$["value"]', "expected": 0, "actual": False}])

    def test_stack_and_council_evidence_and_executable_pins(self):
        for topic, digest, adapter in (
            ("stacks", "b85117c9fb434a7525825aa64b0457715c50d4a1af4663b9b274e73009fe13cb", stacks_original),
            ("diplomacy-council", "13ff1fa5de272d9c0e43f22f7572b1fb17cd43eff2e45de2f50a2aba3fe6fbb6", diplomacy_council),
        ):
            rec = read_json(ROOT / f"observations/smac-gog-classic-pe-{topic}.json")
            self.assertEqual(fingerprint(rec["observations"]), digest)
            meta = rec["reference"]
            self.assertEqual((meta["engine_version"], meta["pefile_version"]), ("2.1.4", "2024.8.26"))
            for key, module in (("adapter_sha256", adapter), ("runtime_sha256", unicorn_runtime)):
                self.assertEqual(meta[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())
            if topic == "stacks":
                self.assertEqual(meta["sources"]["stack_sites.py"],
                                 hashlib.sha256((ROOT / "classic_smac_events/stack_sites.py").read_bytes()).hexdigest())
            else:
                self.assertEqual(meta["runner_sha256"],
                                 hashlib.sha256(Path(diplomacy_council_original.__file__).read_bytes()).hexdigest())
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "terran.exe"
            path.write_bytes(b"fixture")
            with self.assertRaisesRegex(unicorn_runtime.ProbeError, "unsupported executable SHA-256"):
                runtime.BaseRuntime(path, edition="classic")
