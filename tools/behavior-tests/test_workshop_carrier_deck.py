"""Check original Carrier Deck authoring and a matched Needlejet fuel outcome."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-carrier-deck"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopCarrierDeckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.stock, cls.carrier = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {row["id"]: row for row in point["locations"]["elements"]}

    def test_pinned_fixture_and_same_carrier_workshop_authoring(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["DocFlex", "DocAir", "Metal"])
        self.assertEqual(dict(self.inputs[0], ship_prototype=127), self.inputs[1])
        for key in ("opening", "coast", "workshop", "designs"):
            self.assertEqual(self.stock[key], self.carrier[key])
        base = self.carrier["opening"]["world"]["bases"][0]
        self.assertEqual((base["owner"], base["x"], base["y"]), (1, 19, 67))
        self.assertIn({"xy": [20, 66], "contour": 50}, [
            {k: tile[k] for k in ("xy", "contour")} for tile in self.carrier["coast"]["adjacent_shallows"]
        ])
        points = {point["phase"]: point for point in self.carrier["workshop"]}
        self.assertEqual(points["select-transport"]["draft"], {
            "slot": 3, "chassis_id": 3, "weapon_id": 19, "armor_id": 0, "reactor_id": 1,
            "custom_name": "", "ability_flags": 0,
        })
        ability_phases = ("open-ability-picker", "focus-pressure-hull", "focus-carrier-deck")
        for selected, phase in enumerate(ability_phases):
            rows = [row for row in self.elements(points[phase]).values() if row["role"] == "option"]
            self.assertEqual([row["label"] for row in rows], [
                "NO SPECIAL ABILITY", "DEEP PRESSURE HULL: OPERATES UNDERWATER",
                "CARRIER DECK: MOBILE AIRBASE", "REPAIR BAY: REPAIRS GROUND UNITS ON BOARD",
            ])
            self.assertEqual([row["row"] for row in rows if row["selected"]], [selected])
        self.assertEqual(points["choose-carrier-deck"]["draft"],
                         dict(points["select-transport"]["draft"], ability_flags=128))
        self.assertEqual(len(points["apply-carrier"]["designs"]), len(points["choose-carrier-deck"]["designs"]) + 1)
        for phase, cost, stats in (("select-transport", 24, "0-1-3"), ("choose-carrier-deck", 32, "0-1-3 CARRIER"),
                                   ("apply-carrier", 32, "0-1-3 CARRIER")):
            self.assertEqual(points[phase]["render"]["cost_minerals"], cost)
            self.assertEqual(self.elements(points[phase])["draft-stats"]["label"], stats)
        self.assertEqual(self.elements(points["apply-carrier"])["roster-5-label"]["label"], "64. CARRIER")
        self.assertEqual(self.carrier["designs"][-1], {
            "slot": 127, "name": "Carrier Transport", "chassis_id": 3, "weapon_id": 19,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 128, "stored_cost": 4,
            "obsolete_for_player": False, "prototyped": True,
        })

    def test_actors_and_equal_pre_encounter_world(self):
        for output, prototype, name in ((self.stock, 3, "Transport Foil"), (self.carrier, 127, "Carrier Transport")):
            phases = self.phases(output)
            placed = output["placement"]
            ship = placed["ship"]["unit"]
            jet = placed["aircraft"]["unit"]
            self.assertEqual((ship["runtime_id"], ship["prototype_id"], ship["prototype_name"]), (7, prototype, name))
            self.assertEqual((jet["runtime_id"], jet["prototype_id"], jet["prototype_name"]), (8, 67, "Gun Needlejet"))
            for unit in (ship, jet):
                self.assertEqual((unit["owner"], unit["x"], unit["y"], unit["home_base_id"], unit["movement_spent"]),
                                 (1, 19, 67, 0, 0))
            self.assertEqual(phases["both-at-home"]["world"]["units"][-2:], [ship, jet])
            self.assertEqual(phases["ship-at-sea"]["world"]["units"][7], dict(ship, x=20, y=66, movement_spent=3))
            self.assertEqual(phases["select-aircraft"]["world"]["units"][7],
                             dict(ship, x=20, y=66, movement_spent=3, order_code=2))
            self.assertEqual(self.elements(phases["ship-at-sea"])["cargo"]["label"], "CARGO: 0/2")
            self.assertEqual(self.elements(phases["select-aircraft"])["fuel"]["label"], "20/20")
            self.assertEqual(self.elements(phases["aircraft-over-ship"])["fuel"]["label"], "19/20")
            self.assertEqual(phases["aircraft-over-ship"]["world"]["units"][8], dict(jet, x=20, y=66, movement_spent=3))
        stock_world = deepcopy(self.phases(self.stock)["aircraft-over-ship"]["world"])
        stock_world["units"][7].update(prototype_id=127, prototype_name="Carrier Transport")
        self.assertEqual(stock_world, self.phases(self.carrier)["aircraft-over-ship"]["world"])

    def test_same_command_and_only_stock_turn_warning(self):
        for output, order, selection in ((self.stock, 0, [1, 8]), (self.carrier, 1, [0, -1])):
            phases = self.phases(output)
            menu = self.elements(phases["action-menu"])
            self.assertEqual((menu["command-board"]["label"], menu["command-board"]["tone"],
                              menu["command-board"]["bounds"], menu["command-board-shortcut"]["label"]),
                             ("SENTRY/BOARD TRANSPORT", "light", [140, 381, 418, 401], "L"))
            before = deepcopy(phases["action-menu"]["world"])
            before["units"][8]["order_code"] = order
            self.assertEqual(phases["sentry-attempt"]["world"], before)
            self.assertEqual(phases["sentry-attempt"]["selection"], selection)
            self.assertEqual(phases["sentry-attempt"]["boarding_words"], {"7": -1, "8": -1})
        stock = self.phases(self.stock)
        for phase, selected in (("end-warning", 0), ("end-confirm-selected", 1)):
            choice = self.elements(stock[phase])
            self.assertTrue(choice[f"end-choice-{selected}"]["selected"])
            self.assertEqual(choice["end-choice-0"]["label"], "CANCEL.")
            self.assertEqual(choice["end-choice-1"]["label"], "YES, END THE TURN.")
            self.assertEqual(stock[phase]["world"], stock["sentry-attempt"]["world"])
        self.assertNotIn("end-warning", self.phases(self.carrier))

    def test_distinct_settled_fuel_and_matching_world(self):
        for output, fuel, color, work, order, turn in (
            (self.stock, "10/20", [255, 255, 0], 1, 0, 1),
            (self.carrier, "20/20", [0, 255, 0], 0, 1, 2),
        ):
            phases = self.phases(output)
            advanced, preview = phases["end-turn-resolved"], phases["aircraft-preview"]
            self.assertEqual(advanced["world"], preview["world"])
            self.assertEqual(advanced["world"]["turn"], turn)
            self.assertEqual(self.elements(advanced)["mission-year"]["label"], f"MISSION YEAR {2100 + turn}")
            self.assertEqual(advanced["boarding_words"], {"7": -1, "8": -1})
            jet = preview["world"]["units"][8]
            self.assertEqual((jet["x"], jet["y"], jet["work"], jet["order_code"], jet["movement_spent"],
                              jet["damage"]), (20, 66, work, order, 0, 0))
            layout = self.elements(preview)
            self.assertEqual((layout["fuel"]["label"], layout["fuel"]["rgb"], layout["fuel"]["parent"]),
                             (fuel, color, "map-unit-pane"))
            self.assertEqual(layout["activate-title"]["label"], "SELECT UNIT TO ACTIVATE")
            self.assertEqual(layout["activate-0"]["label"], "GREEN GUN NEEDLEJET")
            self.assertTrue(layout["activate-0"]["selected"])
            self.assertFalse(layout["activate-1"]["selected"])
            self.assertEqual(layout["activate-focus"]["parent"], "activate-0")
            for identity, expected in (
                ("fuel", [45, 712, 75, 721]), ("activate-dialog", [199, 301, 825, 469]),
                ("activate-focus", [211, 344, 261, 382]), ("ok", [211, 439, 508, 459]),
                ("cancel", [514, 439, 811, 459]),
            ):
                self.assertEqual(layout[identity]["bounds"], expected)
            ship_name = "GREEN CARRIER TRANSPORT" if order else "GREEN TRANSPORT FOIL"
            self.assertEqual(layout["activate-1"]["label"], ship_name)
        stock = deepcopy(self.phases(self.stock)["end-turn-resolved"])
        carrier = self.phases(self.carrier)["end-turn-resolved"]
        stock["world"]["units"][7].update(prototype_id=127, prototype_name="Carrier Transport")
        stock["world"]["units"][8].update(work=0, order_code=1)
        stock["world"]["turn"] = 2
        self.assertEqual(stock["world"], carrier["world"])
        for key in ("energy", "native_minerals", "tiles"):
            self.assertEqual(stock[key], carrier[key])

    def test_measured_viewport_and_all_seven_players(self):
        for output in (self.stock, self.carrier):
            for point in output["trace"]:
                self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
                self.assertEqual(point["editor"], {"active": False, "used": True})
            layouts = [row["locations"] for row in [*output["workshop"], *output["trace"]]]
            layouts.extend(output["editor_warnings"])
            for actor in output["placement"].values():
                layouts.extend(layout for layout in (actor["menu"], actor["initial"], *actor["pages"], actor["focused"])
                               if layout is not None)
            for layout in layouts:
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                identifiers = {row["id"] for row in layout["elements"]}
                self.assertEqual(len(identifiers), len(layout["elements"]))
                for row in layout["elements"]:
                    x1, y1, x2, y2 = row["bounds"]
                    self.assertTrue(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768, row)
                    if row.get("parent") is not None:
                        self.assertIn(row["parent"], identifiers)


if __name__ == "__main__":
    unittest.main()
