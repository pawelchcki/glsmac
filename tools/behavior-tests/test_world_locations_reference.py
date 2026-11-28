from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{number}" for number in range(1, 8)}


class WorldLocationsReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/world-locations.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-world-locations.json")
        outputs = validate_observations(self.record, suite)
        case, = suite["cases"]
        points = validate_reference_output(outputs[case["id"]], case["input"])
        self.states = {point["id"]: point["state"] for point in points}

    def test_every_tile_address_maps_to_the_staggered_native_grid(self):
        self.assertEqual(self.record["reference"]["contract"], "native-world-locations-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual([state["turn"] for state in self.states.values()], [1, 1, 2])
        coordinates = [(x, y) for y in range(80) for x in range(y % 2, 40, 2)]
        for label, state in self.states.items():
            with self.subTest(checkpoint=label):
                self.assertEqual(state["map"], {"width": 40, "height": 80})
                census = state["world_locations"]
                self.assertEqual(census["native_half_width"], 20)
                self.assertEqual(census["native_tile_count"], 1600)
                self.assertEqual(census["tile_record_bytes"], 44)
                self.assertEqual(census["tile_columns"], [
                    "address_offset_bytes", "x", "y", "climate", "contour", "region",
                    "visibility_mask", "territory_owner_slot", "occupant_slot", "items", "landmarks",
                ])
                self.assertEqual(census["coverage_counts"]["native_tiles_read"], 1600)
                self.assertEqual(census["coverage_counts"]["unique_tile_coordinates"], 1600)
                for index, (tile, expected) in enumerate(zip(census["tiles"], coordinates, strict=True)):
                    self.assertEqual(len(tile), 11)
                    self.assertEqual(tuple(tile[:3]), (index * 44, *expected))
                    self.assertTrue(all(type(value) is int for value in tile))

    def test_each_entity_has_its_observed_tile_and_owner(self):
        for label, state in self.states.items():
            with self.subTest(checkpoint=label):
                census = state["world_locations"]
                counts = census["coverage_counts"]
                self.assertEqual(counts["players"], 7)
                self.assertEqual({player["id"] for player in state["players"]}, OWNERS)
                self.assertEqual(set(census["factions"]), OWNERS)
                tiles = {row[0]: row for row in census["tiles"]}
                for owner, faction in census["factions"].items():
                    slot = int(owner.split(":")[1])
                    expected = [tile[0] for tile in census["tiles"] if tile[7] == slot]
                    self.assertEqual(faction["territory_tile_offsets_bytes"], expected)
                for field, ids, flag in (("bases", "base_ids", 1), ("units", "unit_ids", 2)):
                    entities = state[field]
                    offsets = {entity["tile_offset_bytes"] for entity in entities}
                    native_flags = {tile[0] for tile in census["tiles"] if tile[9] & flag}
                    self.assertEqual(len(entities), 7)
                    self.assertEqual(counts[f"{field}_located"], 7)
                    self.assertEqual({entity["owner"] for entity in entities}, OWNERS)
                    self.assertEqual(counts[f"{field}_flagged_tile_matches"], len(native_flags & offsets))
                    self.assertEqual(counts[f"{field}_tiles_missing_native_flag"], sorted(offsets - native_flags))
                    self.assertEqual(counts[f"{field}_tiles_with_only_native_flag"], sorted(native_flags - offsets))
                    for entity in entities:
                        offset = entity["tile_offset_bytes"]
                        self.assertEqual(tiles[offset][1:3], [entity["x"], entity["y"]])
                        self.assertIn(entity["id"], census["factions"][entity["owner"]][ids])
                    for owner, faction in census["factions"].items():
                        self.assertEqual(faction[ids], [entity["id"] for entity in entities if entity["owner"] == owner])

    def test_census_locations_agree_with_independent_opening_capture(self):
        prior = read_json(DIRECTORY / "observations/smacx-gog-2.0-ai-opening-turns.json")
        prior_observation, = prior["observations"]
        prior_states = {point["id"]: point["state"] for point in prior_observation["output"]["checkpoints"]}
        for current, old in (("first-city", "first-city"), ("held-human-units", "held-year-2101"),
                             ("next-year", "year-2102")):
            for field in ("units", "bases"):
                fields = ("id", "owner", "x", "y")
                self.assertEqual(
                    [tuple(row[key] for key in fields) for row in self.states[current][field]],
                    [tuple(row[key] for key in fields) for row in prior_states[old][field]],
                )

    def test_turn_changes_occupancy_and_visibility_inside_the_same_grid(self):
        first = self.states["first-city"]["world_locations"]
        held = self.states["held-human-units"]["world_locations"]
        next_year = self.states["next-year"]["world_locations"]
        self.assertEqual(first["tiles"], held["tiles"])
        changes = {index: sum(a[index] != b[index] for a, b in zip(first["tiles"], next_year["tiles"], strict=True))
                   for index in range(len(first["tile_columns"]))}
        self.assertEqual(changes, dict(enumerate((0, 0, 0, 0, 0, 0, 10, 0, 7, 13, 0))))
        self.assertEqual(sum(a != b for a, b in zip(first["tiles"], next_year["tiles"], strict=True)), 23)
        for census in (first, held, next_year):
            coverage = census["coverage_counts"]
            for kind in ("units", "bases"):
                self.assertEqual(coverage[f"{kind}_flagged_tile_matches"], 7)
                self.assertEqual(coverage[f"{kind}_tiles_missing_native_flag"], [])
                self.assertEqual(coverage[f"{kind}_tiles_with_only_native_flag"], [])
