"""Verify every deep cross-edition pairing and divergence without the original PE files."""

from collections import Counter
from pathlib import Path
import unittest

from audit import load_references
from classic_smac_deep import edition_matrix as editions
from protocol import ProtocolError, fingerprint

ROOT = Path(__file__).resolve().parent
DIGESTS = {
    "diplomacy": "c2bb7fc33de725e788182cdf65eab5faa0c6748b97906a7b6638d4be9d4a30aa",
    "combat-world": "7dda05d4378d0daa748e0423ef310e07ed48ffaebe2ab23b31e108d577f32a38",
    "ecology-garrison": "fc85c6797c319024ba39b890c1cd659483740d4c5ec32e59afd63372d5d9c980",
    "ai-mapgen": "a8f6d7c87ca31cf5bc183c1deacc0d6a0b5ea2389782abce7b741b181133aafe",
    "ai-map": "22d068b80cb70222abe0091439b74b6e1b8764a9fbce097bc88af42d99e247f0",
}


class DeepEditionComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {topic: list(editions.matrix(topic)) for topic in editions.SOURCES}

    def test_matrix_covers_both_archives_and_pins_every_witness(self):
        for topic, rows in self.rows.items():
            with self.subTest(topic=topic):
                self.assertEqual(fingerprint(rows), DIGESTS[topic])
                classic = [case["id"] for _, case, _ in editions.entries(topic, classic=True)]
                self.assertCountEqual([row["id"] for row in rows if "id" in row], classic)
                expansion = {(src, c["id"]) for src in editions.SOURCES[topic] for _, c, _ in editions.entries(src)}
                self.assertEqual({tuple(ref) for row in rows for ref in row["smax"]}, expansion)
        counts = Counter(row.get("difference_kind", row["status"]) for rows in self.rows.values() for row in rows)
        self.assertEqual(counts, {"equal": 19564, "smax_only_field": 654, "value": 268,
                                  "classic_only": 1238, "smax_only": 3514})

    def test_deep_catalog_owns_all_and_only_deep_records_and_report_is_current(self):
        entries = load_references(ROOT / "classic_smac_deep/reference-catalog.json")
        self.assertEqual({e["id"] for e in entries}, {"classic-smac-deep-" + topic for topic in editions.SOURCES})
        for column, pattern in (("cases", "cases/classic-smac-deep-*.json"),
                                ("observations", "observations/smac-gog-classic-deep-*.json")):
            self.assertEqual({e[column] for e in entries}, {p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern)})
        tables = [line for line in (ROOT / "classic_smac_deep/edition-diff-deep.md").read_text().splitlines()
                  if line.startswith("|")]
        table = editions.summary_table().splitlines()
        self.assertEqual(tables[:len(table)], table)

    def test_every_artillery_schema_gap_and_movement_value_difference(self):
        movement = Counter()
        for row in self.rows["combat-world"]:
            if row["status"] != "different":
                continue
            if row["algorithm"] == "combat.artillery_strengths.v1":
                self.assertEqual(row["differences"], [
                    {"path": '$["battle_state"]', "expected_missing": True, "actual": [0, 0]},
                ])
            else:
                self.assertEqual(row["algorithm"], "world.movement_step_cost.v1")
                delta, = row["differences"]
                self.assertEqual(delta["path"], '$["movement_subunits"]')
                self.assertIn("fungus", row["input"]["destination"]["items"])
                movement[row["input"]["unit_slot"], delta["expected"], delta["actual"]] += 1
        self.assertEqual(movement, {(15, 3, 1): 14, (15, 9, 1): 8, (15, 12, 1): 14, (19, 12, 3): 14})

    def test_all_score_research_and_probe_rate_differences(self):
        choices = Counter()
        for row in self.rows["ai-mapgen"]:
            if row["status"] != "different":
                continue
            paths = tuple(d["path"] for d in row["differences"])
            data = row["input"]
            if row["algorithm"] == "faction.score_and_rankings.v1":
                self.assertEqual(data["player_flags"], 0x100000)
                self.assertEqual(paths, ('$["components"]["victory"]', '$["stored_score"]', '$["total"]'))
            else:
                self.assertEqual(row["algorithm"], "technology.ai_valuation_and_selection.v1")
                self.assertFalse(data["expansion"])
                self.assertTrue(any(c["id"] == 79 and not c["owned"] for c in data["choices"]))
                choices[data["mode"], paths] += 1
        self.assertEqual(choices, {("select", ('$["final_seed"]', '$["selected"]')): 48,
                                   ("select", ('$["final_seed"]',)): 8, ("select", ('$["selected"]',)): 8,
                                   ("select-computer", ('$["selected"]',)): 12})
        deltas = [row for row in self.rows["diplomacy"] if row["status"] == "different"]
        self.assertEqual(len(deltas), 70)
        for row in deltas:
            self.assertEqual(row["algorithm"], "probe.morale_and_mission_rates.v1")
            self.assertEqual(row["input"]["risk"], -1)
            self.assertEqual(row["classic_output"]["rate_text"], "100%")
            self.assertEqual(row["differences"], [{"path": '$["rate_return"]',
                                                   "expected": row["classic_output"]["effective_morale"],
                                                   "actual": -1}])

    def test_atrocity_projection_preserves_the_raw_checkpoint_and_separate_contract(self):
        projected = list(editions.atrocity_projection())
        self.assertEqual(fingerprint(projected), "316e30cb917f0b745fb6e4932605cdb5d3634afc1942d94491977817d4ac0e5c")
        self.assertEqual(Counter(r["checkpoint"] for r in projected), {"before_sanction_notice": 306, "return": 472})
        self.assertEqual({r["id"] for r in projected},
                         {r["id"] for r in self.rows["diplomacy"] if r["status"] == "classic_only"})
        for row in projected:
            self.assertFalse(row["differences"])
            self.assertEqual(len(row["projection"]), 9)
            classic = row["classic_output"]
            if row["checkpoint"] == "before_sanction_notice":
                self.assertEqual(classic["sanctions"], row["input"]["sanctions"])
                self.assertEqual(row["projection"]["sanctions"], classic["sanctions_after_notice"])

    def test_pairing_is_typed_checks_conflicts_and_retains_equivalent_smax_ids(self):
        def entry(source, identity, value, out, *, algorithm="test.v1"):
            return source, dict(id=identity, input={"v": value}, algorithm=algorithm), {"result": out}

        left = entry("classic", "one", 1, [1, 0])
        right = entry("smax", "other", 1, [1, 0])
        extra = entry("smax", "duplicate", 1, [1, 0])
        row, = editions.compare_entries([left], [right, extra])
        self.assertEqual(row["status"], "equal")
        self.assertEqual(row["smax"], [["smax", "other"], ["smax", "duplicate"]])
        for peer in (entry("smax", "bool", True, [1, 0]), entry("smax", "another", 1, [1, 0], algorithm="test.v2")):
            self.assertCountEqual([r["status"] for r in editions.compare_entries([left], [peer])],
                                  ["classic_only", "smax_only"])
        changed = entry("smax", "typed", 1, [True, 0])
        row, = editions.compare_entries([left], [changed])
        self.assertEqual(row["differences"], [{"path": '$["result"][0]', "expected": 1, "actual": True}])
        with self.assertRaisesRegex(ProtocolError, "conflicting duplicate"):
            list(editions.compare_entries([left], [right, changed]))
