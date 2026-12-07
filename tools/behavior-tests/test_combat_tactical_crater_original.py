"""Asset-free checks of the crater stage in the planetary evidence."""

from pathlib import Path
import unittest

from combat_tactical import crater
from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, fingerprint


HERE = Path(__file__).resolve().parent


class CraterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(HERE / "cases/combat-tactical-planetary.json")
        record = read_json(HERE / "observations/smacx-gog-2.0-combat-tactical-planetary.json")
        outputs = validate_observations(record, suite)
        cls.cases = [(row["input"], outputs[row["id"]]) for row in suite["cases"]
                     if row["input"]["stage"] == "crater"]
        cls.by_input = {canonical(v): o for v, o in cls.cases}

    def test_pinned_crater_submatrix(self):
        rows = list(crater.rows())
        self.assertEqual(len(self.cases), 167)
        self.assertEqual(set(map(canonical, rows)), set(self.by_input))
        outputs = [self.by_input[canonical(v)] for v in rows]
        self.assertEqual(fingerprint(outputs), "75d936782cfea5d03506d24e1db90ad7a9ed29d1314b0c6177e7a651e908a937")

    def test_native_passes_and_changed_map_cells(self):
        for v, output in self.cases:
            crater.validate(v)
            self.assertEqual(len(output["passes"]), v["steps"])
            self.assertEqual(output["planet_busting_active"], 1)
            if not v["steps"] or not v["level"]:
                self.assertEqual(output["changed_tiles"], [])
                self.assertEqual(output["seed"], v["seed"])
            points = [tuple(row["xy"]) for row in output["changed_tiles"]]
            self.assertEqual(len(points), len(set(points)))
            for x, y in points:
                self.assertEqual((x + y) % 2, 0)
                self.assertTrue(0 <= x < crater.WIDTH and 0 <= y < crater.HEIGHT)
            for cell in output["changed_tiles"]:
                self.assertTrue(cell["fields"])

    def test_shore_crossing_and_horizontal_wrap(self):
        v = dict(stage="crater", center=[0, 0], level=3, surrounding=4, steps=1, seed=0, wrap=False)
        flat = self.by_input[canonical(v)]
        wrapped = self.by_input[canonical(v | {"wrap": True})]
        self.assertEqual(flat["passes"], [dict(level=2, contour=62, seed=548247209)])
        self.assertEqual([r["xy"] for r in flat["changed_tiles"]], [[0, 0], [2, 0], [1, 1], [0, 2]])
        self.assertEqual([r["xy"] for r in wrapped["changed_tiles"]],
                         [[0, 0], [2, 0], [10, 0], [1, 1], [11, 1], [0, 2]])
        center = flat["changed_tiles"][0]["fields"]
        self.assertEqual((center["items"], center["faction_items"]), (0, [0] * 7))
        self.assertNotEqual(wrapped["seed"], flat["seed"])

    def test_invalid_fixtures(self):
        base = next(crater.rows())
        for patch in (dict(steps=5), dict(steps=True), dict(level=-1), dict(surrounding=7),
                      dict(center=[0, 2]), dict(center=[False, False]), dict(wrap=0),
                      dict(seed=-1), dict(stage="other"), dict(extra="x")):
            with self.subTest(patch=patch), self.assertRaises(ProtocolError):
                crater.validate(base | patch)
