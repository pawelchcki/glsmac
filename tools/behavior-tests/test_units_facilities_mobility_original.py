"""Asset-free integrity, validation and witnesses for the original mobility queries."""

import unittest

from protocol import ProtocolError
from units_facilities.evidence import EvidenceMixin
from units_facilities.mobility_original import ALGORITHM, validate_case


class MobilityTest(EvidenceMixin, unittest.TestCase):
    topic = "mobility"
    case_count = 4498
    observation_sha256 = "50fa30d9560b5048fea52c43324c512004dd78193342db669306a0ec554d94d2"

    def test_validation(self):
        for query, invalid in {
            "fuel": {"chassis": 4, "range_turns": 256, "movement_turns": -1, "moves_spent": True,
                     "reactor": 0, "site": [], "damage": 10},
            "speed": {"road_rate": 0, "design": 512, "reactor": True, "chassis_speed": 128,
                      "damage": -1, "psi_offense": 1, "maritime_owner": False,
                      "cloudbase_owner": 8, "transport_mode": 0, "abilities": ["unknown"]},
            "transport": {"reactor": 0, "chassis": -1, "chassis_cargo": 256, "abilities": ["antigrav"]},
            "cargo": {"morale": 7, "stored_capacity": True, "design": 2.0},
            "drop": {"width": 5, "height": 0, "orbital_tech": -3, "elevator_owner": 0,
                     "tech_owners": 256, "ordinary_range": 501, "faction": 8},
        }.items():
            values = next(c["input"] for c in self.suite["cases"] if c["input"]["query"] == query)
            for field, value in invalid.items():
                with self.subTest(query=query, field=field), self.assertRaises(ProtocolError):
                    validate_case({"algorithm": ALGORITHM, "input": values | {field: value}})
            for altered in (values | {"extra": 0}, {k: v for k, v in values.items() if k != "query"},
                            values | {"query": []}):
                with self.assertRaises(ProtocolError):
                    validate_case({"algorithm": ALGORITHM, "input": altered})
        sample = self.suite["cases"][0]
        for abilities in (["slow", "slow"], ["slow", "antigrav"], {}, [False]):
            with self.assertRaises(ProtocolError):
                validate_case(sample | {"input": sample["input"] | {"abilities": abilities}})
        with self.assertRaises(ProtocolError):
            validate_case(sample | {"algorithm": "unit.unavailable.v1"})

    def test_speed_reactor_damage_series(self):
        rows = [c for c in self.suite["cases"] if c["id"].startswith("speed-damage-")]
        for chassis in range(9):
            for reactor in range(1, 5):
                points = [self.outputs[c["id"]] for c in rows
                          if c["input"]["chassis"] == chassis and c["input"]["reactor"] == reactor]
                self.assertEqual(len(points), 8)
                self.assertEqual(len({o["prototype_subunits"] for o in points}), 1)
                speeds = [o["vehicle_subunits"] for o in points]
                self.assertEqual(speeds, sorted(speeds, reverse=True))
                if chassis >= 5:
                    self.assertEqual(len(set(speeds)), 1)
        for chassis, value in ((0, 3), (3, 6), (5, 21)):
            self.assertEqual(self.outputs[f"speed-damage-{chassis}-r1-d9"]["vehicle_subunits"], value)

    def test_independent_project_ownership_and_elite(self):
        # Design 64 is a faction-1 slot, and the vehicle is faction 7.
        for chassis, cloudbase, maritime, expected in (
                (3, 1, None, (15, 15)), (3, None, 7, (15, 21)),
                (5, 1, None, (27, 27)), (5, None, 7, (21, 21))):
            out = self.outputs[f"speed-independent-{chassis}-cloud{cloudbase}-sea{maritime}"]
            self.assertEqual((out["prototype_subunits"], out["vehicle_subunits"]), expected)
        for design, psi, expected in ((19, 0, (0, 0)), (64, 0, (18, 15)), (63, 1, (15, 15))):
            out = self.outputs[f"speed-elite-d{design}-psi{psi}-m6-rate3"]
            self.assertEqual((out["vehicle_subunits"], out["vehicle_without_elite_subunits"]), expected)
        for transport, mask, expected in ((0, 0, 30), (0, 2, 36), (0, 4, 36), (1, 4, 15)):
            self.assertEqual(self.outputs[f"speed-air-5-r1-transport{transport}-mask{mask}"]["vehicle_subunits"],
                             expected)

    def test_capacity_rounding_and_native_slots(self):
        for key, expected in (("transport-3-c3-r3-heavy_transport-slow", 6),
                              ("transport-3-c255-r4-heavy_transport", 1530)):
            self.assertEqual(self.outputs[key], {"design_capacity": expected})
        for design, cap, psi, expected in ((15, 4, 0, 7), (16, 4, 0, 4), (16, 4, 1, 7),
                                           (64, 4, 1, 4), (15, 0, 0, 0)):
            self.assertEqual(self.outputs[f"cargo-d{design}-c{cap}-psi{psi}-m6"], {"vehicle_capacity": expected})

    def test_orbital_tech_project_and_range_boundaries(self):
        for tech, owners, elevator, expected in ((42, 0, None, 8), (42, 128, None, 80),
                                                (42, 2, 7, 80), (88, 128, 1, 8)):
            key = f"drop-f7-40x80-t{tech}-o{owners}-e{elevator}"
            self.assertEqual(self.outputs[key], {"drop_range": expected})
        self.assertEqual(self.outputs["drop-rule-500-e7"], {"drop_range": 64})
        self.assertEqual(self.outputs["drop-rule-500-eNone"], {"drop_range": 500})

    def test_aircraft_counter_and_expiry(self):
        def upkeep(turn, spent):
            return self.outputs[f"fuel-ch5-range2-turn{turn}-spent{spent}-open"]["turn_upkeep"]

        self.assertEqual(upkeep(0, 0), {"checkpoint": "incremented_before_return", "damage": 0,
                                         "movement_turns": 1, "state_flags": 0})
        self.assertEqual(upkeep(1, 29), {"checkpoint": "before_vehicle_destruction", "damage": 10,
                                          "movement_turns": 1, "state_flags": 4})
        self.assertEqual(upkeep(1, 30), {"checkpoint": "next_vehicle", "damage": 0,
                                          "movement_turns": 1, "state_flags": 0})
        gravship = self.outputs["fuel-ch7-range0-turn3-spent0-open"]
        self.assertEqual(gravship["turn_upkeep"]["movement_turns"], 3)
        self.assertEqual(gravship["order_arrival"]["checkpoint"], "continue_order")
        self.assertEqual(self.outputs["fuel-range255-turn253"]["turn_upkeep"]["movement_turns"], 254)
        self.assertEqual(self.outputs["fuel-range255-turn254"]["turn_upkeep"]["checkpoint"],
                         "before_vehicle_destruction")

    def test_arrival_refuels_on_airfields_and_carrier(self):
        for site in ("base", "airbase", "carrier"):
            point = self.outputs[f"fuel-ch5-range2-turn1-spent0-{site}"]
            self.assertEqual(point["order_arrival"], {"checkpoint": "refuelled_before_skip",
                                                      "damage": 0, "movement_turns": 0, "state_flags": 0})
            self.assertEqual(point["turn_upkeep"]["movement_turns"], 1)
        for site in ("open", "escort"):
            point = self.outputs[f"fuel-ch5-range2-turn1-spent0-{site}"]
            self.assertEqual(point["order_arrival"]["checkpoint"], "before_home_order")
            self.assertEqual(point["order_arrival"]["movement_turns"], 1)

    def test_copter_emergency_damage_boundary(self):
        for initial, final, checkpoint in ((27, 39, "next_vehicle"), (28, 40, "before_vehicle_destruction")):
            point = self.outputs[f"fuel-damage-ch6-r4-d{initial}"]["turn_upkeep"]
            self.assertEqual(point, {"checkpoint": checkpoint, "damage": final,
                                     "movement_turns": 0, "state_flags": 4})


if __name__ == "__main__":
    unittest.main()
