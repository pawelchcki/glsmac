"""Asset-free checks for the operation mix and adversarial inputs in AI and SMAX."""

import json
from collections import defaultdict
import unittest

from ai_mapgen import design_original as design, map_original as terrain
from ai_mapgen import score_original as score, tech_original as tech, zoc_original as zoc
from heldout_stress.common import case_path
from smax_expansion import alien_original as alien, factions_original as faction
from smax_expansion import native_original as native, nexus_original as nexus, projects_original as projects


class AiSmaxCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = defaultdict(list)
        for case in json.loads(case_path("ai-smax").read_text())["cases"]:
            data = case["input"]
            operation = data.get("operation", data.get("mode"))
            if case["algorithm"] == native.ALGORITHM:
                operation = data["query"]
            cls.groups[case["algorithm"], operation].append(data)

    def inputs(self, algorithm, operation=None):
        return self.groups[algorithm, operation]

    def endpoints(self, algorithm, field, low, high, operation=None):
        values = {row[field] for row in self.inputs(algorithm, operation)}
        self.assertTrue({low, high} <= values, (algorithm, operation, field, values))

    def test_all_operations(self):
        operations = {
            tech.ALGORITHM: ("value", "select", "select-computer"),
            score.ALGORITHM: ("score", "rankings"),
            alien.ALGORITHM: ("generators", "convene"),
            faction.ALGORITHM: ("ability", "psych", "tech_share", "tech_conquest"),
            native.ALGORITHM: ("lifecycle", "tower", "artillery"),
        }
        for algorithm in (design.WEAPON, design.ARMOR, design.CHASSIS, design.REACTOR,
                          terrain.ELEVATION, terrain.EDIT, terrain.BONUS, zoc.ALGORITHM,
                          nexus.ALGORITHM, projects.ALGORITHM):
            operations[algorithm] = (None,)
        self.assertEqual({(alg, op): 72 for alg, ops in operations.items() for op in ops},
                         {key: len(rows) for key, rows in self.groups.items()})

    def test_ai_boundaries_and_stacks(self):
        self.endpoints(tech.ALGORITHM, "seed", 0, 0xFFFFFFFF, "select")
        self.endpoints(tech.ALGORITHM, "psi_rule", -25, 25, "value")
        self.endpoints(terrain.ELEVATION, "sea_level", -64, 64)
        self.endpoints(terrain.BONUS, "map_seed", 0, 65535)
        self.endpoints(terrain.EDIT, "draw_state", 0, 0xFFFFFFFF)
        self.endpoints(design.WEAPON, "budget", -16, 255)
        self.endpoints(design.CHASSIS, "speed_request", -2, 255)
        rankings = self.inputs(score.ALGORITHM, "rankings")
        self.assertEqual({0, 999, 1000}, {row["turn"] for row in rankings})
        self.assertEqual({True, False}, {row["objective_only"] for row in rankings})
        maps = self.inputs(zoc.ALGORITHM)
        self.assertEqual({True, False}, {row["flat"] for row in maps if any(
            abs(cell["at"][0] - row["at"][0]) > 2 for cell in row["occupants"])})
        self.assertEqual({0, 1, 2, 3}, {len(cell["stack"]) for row in maps for cell in row["occupants"]})

    def test_expansion_boundaries_and_rosters(self):
        self.endpoints(alien.ALGORITHM, "minimum_population", 1, 999, "generators")
        self.endpoints(faction.ALGORITHM, "research", 0, 100000, "tech_conquest")
        self.endpoints(native.ALGORITHM, "fungus_tiles", 0, 0xFFFFFFFF, "tower")
        self.endpoints(native.ALGORITHM, "vehicle_flags", 0, 65535, "lifecycle")
        self.endpoints(native.ALGORITHM, "weapon_rating", -128, 127, "artillery")
        self.endpoints(projects.ALGORITHM, "intake", 0, 12000)
        self.endpoints(projects.ALGORITHM, "mineral_surplus", -32, 255)
        for name in projects.PROJECTS:
            self.assertEqual(set(projects.PROJECT_SITES),
                             {row["projects"][name] for row in self.inputs(projects.ALGORITHM)})
        rows = self.inputs(nexus.ALGORITHM)
        self.assertEqual(set(range(1, 10)), {len(row["tiles"]) for row in rows})
        for i in range(7):
            self.assertTrue({-4, 4} <= {row["innate_planet"][i] for row in rows})


if __name__ == "__main__":
    unittest.main()
