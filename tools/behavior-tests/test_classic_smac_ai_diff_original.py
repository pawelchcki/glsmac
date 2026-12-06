"""Recompute the complete cross-edition strategy matrix using only archived data."""

from collections import Counter
import hashlib
from pathlib import Path
import unittest

from audit import load_references
from classic_smac_ai import edition_matrix as editions
from compare import read_json
from protocol import fingerprint

ROOT = Path(__file__).resolve().parent
DIGESTS = {
    "social": "c36c524b39b6dc2627013101f64ecb4b1cd665afcbaba373b87f7cea4ab09b2e",
    "production": "e1b214e400b85b73ab27221baad7b14ce4cf42c1038212f20cd0b3739f1aa890",
    "governor": "5af2f18f40fe4f101caeb9eefdfed5275cfcc50cbe638aee9063f6b9f7c19591",
    "diplomacy": "c265631b44ed97b2e2e9ba20395dcbf888ea10ff2e366902dbc3835d2ed156d2",
    "colony": "0b3a36937d5189790646782fa6a8381b873136966d039bc163d990856d13762e",
}


class EditionMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {topic: list(editions.matrix(topic)) for topic in editions.TOPICS}

    def test_matrix_binds_every_original_case_and_compares_all_fields(self):
        for topic, rows in self.rows.items():
            with self.subTest(topic=topic):
                classic = {c["id"] for _, c, _ in editions.entries(topic, classic=True)}
                expansion = {(src, c["id"]) for src, c, _ in editions.entries(topic, classic=False)}
                self.assertCountEqual([row["id"] for row in rows if "id" in row], classic)
                self.assertEqual({tuple(peer) for row in rows for peer in row["smax"]}, expansion)
                self.assertEqual(fingerprint(rows), DIGESTS[topic])
        counts = Counter(row["status"] for rows in self.rows.values() for row in rows)
        self.assertEqual(counts, {"equal": 12486, "different": 196, "smax_only": 684})

    def test_every_value_difference_has_an_observed_production_or_water_mode_witness(self):
        retool = Counter()
        retool_named = Counter()
        maintenance = Counter()
        sites = Counter()
        for topic, rows in self.rows.items():
            for row in rows:
                if row["status"] != "different":
                    continue
                delta, = row["differences"]
                data = row["input"]
                match topic, delta["path"]:
                    case "production", '$["retool_class"]':
                        retool[data["strictness"]] += 1
                        items = {data["item"], data["queued"]}
                        retool_named[items.isdisjoint({-64, -106})] += 1
                    case "production", '$["energy_credits"]':
                        self.assertEqual(delta["expected"], data["nominal_fee"])
                        self.assertEqual(delta["actual"], 0)
                        maintenance[delta["expected"]] += 1
                    case "colony", '$["site_value"]':
                        self.assertIs(data["water_mode"], True)
                        sites[delta["expected"] < delta["actual"]] += 1
                    case _:
                        self.fail(row)
        self.assertEqual(retool, {1: 33, 2: 51, 3: 15})
        self.assertEqual(retool_named, {True: 54, False: 45})
        self.assertEqual(maintenance, {1: 18, 7: 18})
        self.assertEqual(sum(sites.values()), 61)
        self.assertEqual(set(sites), {False, True})

    def test_settlement_controls_with_only_the_smax_mode_changed(self):
        for classic in (True, False):
            with self.subTest(classic=classic):
                boards = {}
                for _, case, output in editions.entries("colony", classic=classic):
                    if case["algorithm"] != "ai.strategy_colony_site.v1":
                        continue
                    data = dict(case["input"])
                    water_mode = data.pop("water_mode")
                    scores = boards.setdefault(fingerprint(data), {})
                    scores[water_mode] = output["site_value"]
                toggles = [scores for scores in boards.values() if len(scores) == 2]
                self.assertEqual(len(toggles), 336)
                self.assertEqual(sum(pair[False] != pair[True] for pair in toggles), 0 if classic else 57)

    def test_unpaired_inputs_account_for_each_edition_limit(self):
        limits = Counter()
        for topic, rows in self.rows.items():
            for row in rows:
                if row["status"] != "smax_only":
                    continue
                data = row["input"]
                if topic == "diplomacy" and any(p.get("alien") for p in data["profiles"].values()):
                    limits["alien"] += 1
                elif topic == "production" and 64 in data.get("installed", []):
                    limits["installed 64"] += 1
                elif topic == "production" and data.get("facility") == 41:
                    limits["maintenance 41"] += 1
                else:
                    self.fail(row)
        self.assertEqual(limits, {"alien": 12, "installed 64": 528, "maintenance 41": 144})

    def test_catalog_file_bindings_recorded_sources_and_published_matrix(self):
        refs = load_references(ROOT / "classic_smac_ai/reference-catalog.json")
        self.assertEqual({r["id"] for r in refs}, {f"classic-smac-ai-{t}" for t in editions.TOPICS})
        for column, pattern in (("cases", "cases/classic-smac-ai-*.json"),
                                ("observations", "observations/smac-gog-classic-ai-*.json")):
            self.assertEqual({r[column] for r in refs}, {p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern)})
        for ref in refs:
            self.assertEqual(ref["cases"], f"cases/{ref['id']}.json")
            archive = ref["id"].replace("classic-smac", "smac-gog-classic")
            self.assertEqual(ref["observations"], f"observations/{archive}.json")
            metadata = read_json(ROOT / ref["observations"])["reference"]
            self.assertEqual(metadata["engine_version"], "2.1.4")
            for path, digest in metadata["source_sha256"].items():
                self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest, path)
        report = (ROOT / "classic_smac_ai/edition-diff-ai.md").read_text()
        self.assertIn(editions.summary_table() + "\n", report)
