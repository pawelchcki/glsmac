"""Verify original production of the same recipe after actual Workshop slot reuse."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
SLUG = "design-workshop-recreated-design-production"
PAIRED = "design-workshop-retired-design-recreation"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


def pack(slug):
    suite = read_json(UI / f"cases/{slug}.json")
    record = read_json(UI / f"observations/smacx-gog-2.0-{slug}.json")
    case, = suite["cases"]
    return case, record, validate_observations(record, suite)[case["id"]]["trace"]


class WorkshopRecreatedDesignProductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case, cls.record, cls.trace = pack(SLUG)
        cls.points = {point["action"]: point for point in cls.trace}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_fresh_original_repeats_bind_prepared_design_and_each_input(self):
        _, paired, known = pack(PAIRED)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(self.record["reference"]["paired_adapter_sha256"], paired["reference"]["adapter_sha256"])
        for key in ("executable_sha256", "assets_sha256", "engine_version", "map_sha256", "gaian_source"):
            self.assertEqual(self.record["reference"][key], paired["reference"][key])
        source, = [dict(row, hurry_quote=None) for row in known if row["action"] == self.case["input"]["start_checkpoint"]]
        del source["workshop_preview"]
        self.assertEqual(self.trace[0], source)
        self.assertEqual(len(self.trace), 16)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.trace), 422)
        for step, point in zip(self.case["input"]["steps"], self.trace[1:], strict=True):
            self.assertEqual((point["action"], point["screen"], point["world"]["turn"], point["controls"]),
                             (step["id"], step["screen"], step["turn"], step["controls"]))
            self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
            self.assertEqual(set(point["energy"]), set("1234567"))
            self.assertEqual(point["editor"], {"active": False, "used": True})

    def test_change_offers_the_recreated_slot_at_the_existing_prototyped_cost(self):
        _, _, paired = pack(PAIRED)
        source, = [row for row in paired if row["action"] == "apply-recreated-design"]
        prototype, = [row for row in source["prototypes"] if row["slot"] == 66]
        self.assertEqual(source["workshop_preview"]["cost_minerals"], 16)
        self.assertEqual((prototype["stored_cost"], prototype["prototyped"], prototype["obsolete_for_player"]),
                         (2, True, False))
        for point in self.trace:
            self.assertEqual(point["prototypes"], source["prototypes"])
        selected = self.points["select-recreated-laser"]
        chooser = selected["picker"]
        self.assertEqual(chooser["selected_index"], 0)
        self.assertEqual(chooser["options"][0], {
            "native_id": 66, "label": "Laser Infantry", "details": ["15 turns", "2-1-1"],
        })
        self.assertEqual(selected["world"]["bases"][0]["project_id"], -69)
        self.assertEqual(self.elements("select-recreated-laser")["option-0"]["bounds"], [176, 69, 308, 174])
        self.assertTrue(self.elements("select-recreated-laser")["option-0"]["selected"])
        city = self.points["set-laser-project"]
        self.assertEqual((city["world"]["bases"][0]["project_id"], city["world"]["bases"][0]["raw_minerals"]), (66, 1))
        self.assertEqual(city["cities"][0]["waiting"], [2])
        self.assertEqual(self.elements("set-laser-project")["turn-estimate"]["label"], "TURNS: 15")

    def test_original_quote_cancel_and_full_price_preserve_all_other_same_turn_state(self):
        initial = self.points["set-laser-project"]
        for action, focus in (("request-hurry", 0), ("reopen-hurry", 0), ("select-full-hurry", 1)):
            with self.subTest(action=action):
                point = self.points[action]
                self.assertEqual(point["hurry_quote"], {"full_cost_energy": 82, "available_energy": 115, "selected": focus})
                self.assertEqual(self.elements(action)["choice-highlight"]["parent"], f"option-{focus}")
                for key in ("world", "energy", "cities", "map_selection"):
                    self.assertEqual(point[key], initial[key])
        after_cancel = self.points["decline-hurry"]
        for key in ("world", "energy", "cities", "map_selection"):
            self.assertEqual(after_cancel[key], initial[key])
        confirmation = self.elements("select-full-hurry")
        self.assertEqual(confirmation["option-1"]["label"], "SPEND 82 ENERGY CREDITS.")
        self.assertEqual(confirmation["choice-highlight"]["bounds"], [212, 398, 809, 418])
        after = self.points["pay-full-hurry"]
        self.assertEqual(after["energy"], dict(initial["energy"], **{"1": 33}))
        bases = [dict(initial["world"]["bases"][0], raw_minerals=16), *initial["world"]["bases"][1:]]
        self.assertEqual(after["world"], dict(initial["world"], bases=bases))
        self.assertEqual(after["cities"], initial["cities"])
        self.assertEqual([row["runtime_id"] for row in after["world"]["units"] if row["owner"] == 1], [0])
        self.assertEqual(self.elements("pay-full-hurry")["turn-estimate"]["label"], "TURNS: 0")
        self.assertEqual(self.elements("pay-full-hurry")["city-credits"]["label"], "33")

    def test_ordinary_turn_builds_new_slot_66_unit_and_activates_waiting_scout(self):
        funded = self.points["funded-map"]
        birth = self.points["complete-original-turn"]
        self.assertEqual(birth["controls"], [[893, 584]])
        self.assertEqual(self.elements("funded-map")["turn-complete"]["bounds"], [783, 572, 1016, 595])
        self.assertEqual((birth["world"]["turn"], birth["modal_state"], birth["screen"]), (6, 0, "map"))
        self.assertEqual(birth["map_selection"], {"mode": 1, "unit_runtime_id": 7})
        self.assertEqual([u for u in birth["world"]["units"] if u["owner"] == 1], [
            funded["world"]["units"][0],
            {"runtime_id": 7, "owner": 1, "x": 19, "y": 67, "prototype_id": 66, "prototype_name": "Laser Infantry",
             "damage": 0, "order_code": 0, "movement_spent": 0, "work": 0, "home_base_id": 0},
        ])
        self.assertEqual((funded["cities"][0]["current"], funded["cities"][0]["waiting"]), (66, [2]))
        self.assertEqual((birth["cities"][0]["current"], birth["cities"][0]["waiting"]), (2, []))
        self.assertEqual(birth["world"]["bases"][0]["raw_minerals"], 1)
        self.assertEqual(birth["energy"]["1"], 35)
        self.assertEqual(birth["cities"][1:], funded["cities"][1:])
        display = self.elements("complete-original-turn")
        self.assertEqual(display["production-notice"]["label"],
                         "GAIA'S LANDING BUILDS LASER INFANTRY. 1 ITEM LEFT IN PRODUCTION QUEUE.")
        self.assertEqual(display["production-notice"]["bounds"], [294, 589, 663, 599])
        self.assertEqual([(display[key]["label"], display[key]["bounds"]) for key in ("produced-unit", "produced-home")],
                         [("LASER INFANTRY", [33, 642, 111, 653]), ("GAIA'S LANDING", [15, 684, 96, 695])])

    def test_reopen_after_birth_shows_scout_and_still_offers_the_same_laser(self):
        city = self.elements("open-city-after-birth")
        self.assertEqual(city["active-project"]["label"], "SCOUT PATROL")
        self.assertEqual(city["turn-estimate"]["label"], "TURNS: 7")
        self.assertEqual(city["waiting-1"]["label"], "1. EMPTY SLOT")
        self.assertEqual(city["city-credits"]["label"], "35")
        before = self.points["open-change"]["picker"]["options"]
        after = self.points["open-offers-after-birth"]["picker"]
        self.assertEqual(after["options"], before)
        self.assertEqual(after["options"][after["selected_index"]]["native_id"], 2)
        produced = self.points["complete-original-turn"]
        for action in ("cancel-offers", "finish-map"):
            for key in ("cities", "energy", "world", "prototypes", "map_selection"):
                self.assertEqual(self.points[action][key], produced[key])

    def test_measured_elements_have_unique_names_and_valid_viewport_geometry(self):
        for point in self.trace:
            with self.subTest(action=point["action"]):
                locations = point["locations"]
                self.assertEqual(locations["space"], "viewport-pixels-top-left")
                self.assertEqual(locations["size"], [1024, 768])
                elements = locations["elements"]
                names = {row["id"] for row in elements}
                self.assertEqual(len(names), len(elements))
                for row in elements:
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    self.assertIn(row["parent"], names | {None})


if __name__ == "__main__":
    unittest.main()
