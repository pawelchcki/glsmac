"""Recompute the complete two-edition matrix without executables or emulator packages."""

from collections import Counter
from pathlib import Path
import unittest

from audit import load_references
from classic_smac_units_base import edition_matrix as editions
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).resolve().parent
MATRIX_DIGESTS = {
    "units": "c47c0036d8ed093196f53b8d1718a870dfb7300645ed5a92d6e7781868f79f29",
    "facilities": "11d2a9aded03fd93c65f46b9da0e430236a3032a5ddf41875ab86dd1252f1df5",
    "orbital": "1ea8c6a74734f508da02dad96c6f7e4c56a4cdadb11e6a23dd7b3d204429a568",
    "lifecycle": "38c66933a13883bfbaa5bd887daeced94e9c2d6b38e6a314a0df2e61692779af",
}


class UnitsBaseEditionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {topic: list(editions.matrix(topic)) for topic in editions.PEERS}

    def test_all_ten_peer_archives_and_every_classic_case_accounted_for(self):
        peer_archives = {name for peers in editions.PEERS.values() for name in peers}
        fixtures = {f.stem for prefix in ("units-facilities-", "base-lifecycle-")
                    for f in (ROOT / "cases").glob(prefix + "*.json")}
        self.assertEqual(peer_archives, fixtures)
        self.assertEqual(len(peer_archives), 10)
        all_peers = set()
        for topic, rows in self.rows.items():
            classic = [case["id"] for _, case, _ in editions.entries(topic, classic=True)]
            self.assertCountEqual([row["id"] for row in rows if "id" in row], classic)
            peers = {(src, c["id"]) for src in editions.PEERS[topic] for _, c, _ in editions.entries(src)}
            self.assertEqual({tuple(peer) for r in rows for peer in r["smax"]}, peers)
            all_peers.update(peers)
            self.assertEqual(fingerprint(rows), MATRIX_DIGESTS[topic])
        self.assertEqual(len(all_peers), 19275)
        self.assertEqual(Counter(r["status"] for rows in self.rows.values() for r in rows),
                         dict(equal=16188, different=31, classic_only=1070, smax_only=3056))

    def test_every_value_difference_is_localized_to_these_numeric_designs(self):
        counts = Counter()
        for rows in self.rows.values():
            for r in rows:
                if r["status"] != "different":
                    continue
                self.assertEqual(r["algorithm"], "unit.mobility_capacity_range.v1")
                data = r["input"]
                counts[data["query"]] += 1
                if data["query"] == "speed":
                    self.assertEqual(data["design"], 19)
                    fields = ("prototype_subunits", "vehicle_subunits", "vehicle_without_elite_subunits")
                    self.assertEqual(tuple(d["path"] for d in r["differences"]), tuple(f'$["{k}"]' for k in fields))
                    self.assertTrue(all(r["classic_output"][k] > 0 and r["smax_output"][k] == 0 for k in fields))
                else:
                    self.assertEqual((data["query"], data["design"], data["psi_offense"]), ("cargo", 15, False))
                    self.assertEqual([d["path"] for d in r["differences"]], ['$["vehicle_capacity"]'])
        self.assertEqual(counts, {"speed": 12, "cargo": 19})

    def test_capture_projection_is_complete_and_excludes_modified_inputs_from_exact_totals(self):
        projected = list(editions.capture_projection())
        self.assertEqual(fingerprint(projected), "76a28ea6bd823a16638b10235de9b3fd83b3e8942cd42a1388be6c68ce43bfbf")
        only = {r["smax"][0][1] for r in self.rows["lifecycle"]
                if r["algorithm"] == "base_lifecycle.capture.v1" and r["status"] == "smax_only"}
        self.assertCountEqual([r["smax_id"] for r in projected], only)
        self.assertEqual(Counter(r["status"] for r in projected),
                         dict(equal=1132, different=100, no_classic_counterpart=24))
        self.assertTrue(all(r["input_changes"] for r in projected))
        different = [r for r in projected if r["status"] == "different"]
        self.assertEqual(Counter(d["path"] for r in different for d in r["differences"]),
                         {'$["tech_picker"]': 100, '$["captor_research"]': 76})
        for row in different:
            self.assertIn({"path": '$["faction_techsteal"]', "expected": True, "actual": False},
                          row["input_changes"])

    def test_catalog_and_report_bind_all_four_suites(self):
        catalog = load_references(ROOT / "classic_smac_units_base/reference-catalog.json")
        self.assertEqual({r["id"] for r in catalog}, {"classic-smac-ub-" + t for t in editions.PEERS})
        for column, pattern in (("cases", "cases/classic-smac-ub-*.json"),
                                ("observations", "observations/smac-gog-classic-ub-*.json")):
            self.assertEqual({r[column] for r in catalog}, {str(p.relative_to(ROOT)) for p in ROOT.glob(pattern)})
        document = (ROOT / "classic_smac_units_base/edition-diff-ub.md").read_text()
        self.assertIn(editions.summary(editions.PEERS), document)

    def test_join_distinguishes_typed_inputs_outputs_and_conflicting_duplicates(self):
        def entry(identity, value, output):
            return "source", dict(id=identity, input={"value": value}, algorithm="test.v1"), {"out": output}

        fixture = entry("first", 1, 0)
        duplicate = entry("second", 1, 0)
        row, = editions.compare_entries([fixture], [duplicate, fixture])
        self.assertEqual(row["smax"], [["source", "second"], ["source", "first"]])
        self.assertEqual(row["status"], "equal")
        typed = list(editions.compare_entries([fixture], [entry("bool", True, 0)]))
        self.assertCountEqual([r["status"] for r in typed], ["classic_only", "smax_only"])
        row, = editions.compare_entries([fixture], [entry("output", 1, False)])
        self.assertEqual(row["status"], "different")
        self.assertEqual(row["differences"], [{"path": '$["out"]', "expected": 0, "actual": False}])
        with self.assertRaisesRegex(ProtocolError, "conflicting duplicate input"):
            list(editions.compare_entries([fixture], [duplicate, entry("conflicting", 1, 2)]))
