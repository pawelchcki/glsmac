"""Verify only the original unit home field changes in the Classic Dogpile correction."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical
from ui.classic_dogpile_home_slots_contract import corrected_world, state_digest


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
WORLD = "classic-dogpile-home-slots-opening"
LEGACY = {
    False: ("smac-gog-classic-hotseat-dogpile-world.json",
            "bb2275cb464adc6063bb36f7a501f89424c648c345e9ca3d7f77ea23afb4f25b"),
    True: ("smac-gog-classic-hotseat-dogpile-seeded.json",
           "c2f5fbadff166d7adaa1b8097df4bb281a901a08dd97f3ded0a870c4d00f8883"),
}


def by_pointer(document, pointer):
    node = document
    for token in pointer.removeprefix("/").split("/"):
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


class ClassicDogpileHomeSlotsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-dogpile-home-slots.json")
        cls.cases = {case["id"]: case for case in suite["cases"]}
        cls.record = read_json(UI / "observations/smac-gog-classic-dogpile-home-slots.json")
        cls.outputs = validate_observations(cls.record, suite)
        cls.sources = {seeded: read_json(UI / "observations" / label) for seeded, (label, _) in LEGACY.items()}

    def stages(self):
        for identity, case in self.cases.items():
            output = self.outputs[identity]
            seeded = "seed" in case["input"]
            for correction in output["checkpoints"]:
                yield identity, correction, by_pointer(self.sources[seeded], correction["legacy_state_pointer"])

    def test_sidecar_binds_both_historical_calibration_packages_and_pinned_original(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_dogpile_home_slots.v1")
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual(len(self.outputs), 4)
        for identity, case in self.cases.items():
            output = self.outputs[identity]
            seeded = "seed" in case["input"]
            label, checksum = LEGACY[seeded]
            self.assertEqual(sha256((UI / "observations" / label).read_bytes()).hexdigest(), checksum)
            self.assertEqual(output["legacy"],
                             {"file": f"observations/{label}", "case": case["input"]["legacy_case"],
                              "observation_sha256": checksum, "full_original_match": True})
            self.assertEqual(output["native_unit_fields"], {"legacy": 12, "home_slot": 46})
            self.assertEqual([row["id"] for row in output["checkpoints"]], case["input"]["checkpoints"])
            if seeded:
                seed = case["input"]["seed"]
                self.assertEqual(output["seed_readback"], {"crt": seed, "game": seed})
            else:
                self.assertNotIn("seed_readback", output)
            for row in output["checkpoints"]:
                _, _, index, _, _, checkpoint, _ = row["legacy_state_pointer"].split("/")
                old = self.sources[seeded]["observations"][int(index)]
                self.assertEqual(old["id"], case["input"]["legacy_case"])
                self.assertEqual(old["output"]["checkpoints"][int(checkpoint)]["id"], row["id"])

    def test_both_fields_cover_all_original_unit_rows_and_only_home_changes(self):
        counts = []
        for identity, correction, legacy in self.stages():
            with self.subTest(case=identity, stage=correction["id"]):
                before = canonical(legacy)
                self.assertEqual(correction["legacy_world_sha256"], state_digest(legacy))
                corrected = corrected_world(legacy, correction)
                self.assertEqual(correction["corrected_world_sha256"], state_digest(corrected))
                changes = 0
                old_row_fields = []
                for old, new, readback in zip(legacy["units"], corrected["units"], correction["units"], strict=True):
                    self.assertEqual((readback["unit_id"], readback["native_slot"], readback["legacy_byte_12"]),
                                     (old["id"], old["native_slot"], old["home_slot"]))
                    self.assertEqual(new["home_slot"], readback["home_slot"])
                    home = (legacy["bases"][new["home_slot"]] if new["home_slot"] >= 0 else None)
                    link = {"id": home["id"], "name": home["name"]} if home else None
                    self.assertEqual(readback["home_base"], link)
                    changes += old["home_slot"] != new["home_slot"]
                    old_row_fields.append({**new, "home_slot": old["home_slot"]})
                counts.append((len(corrected["units"]), changes))
                self.assertEqual(changes, correction["changed_units"])
                self.assertGreater(changes, 0)
                self.assertEqual(canonical({**corrected, "units": old_row_fields}), before)
                self.assertEqual(canonical(legacy), before)
        self.assertEqual(counts, [(64, 63), (64, 63), (63, 62), (64, 63), (66, 65)])

    def test_painted_spartan_home_discriminates_the_two_field_offsets(self):
        result = self.outputs[WORLD]
        readback = result["painted_home_match"]
        self.assertEqual((readback["checkpoint"], readback["unit_id"], readback["world_tile"], readback["home_slot"]),
                         ("spartan-objectives-closed", "classic-unit:50", [8, 48], 11))
        self.assertEqual(readback["painted_home"]["label"], "ASSASSIN'S REDOUBT")
        for checkpoint in result["checkpoints"]:
            unit = checkpoint["units"][50]
            self.assertEqual((unit["legacy_byte_12"], unit["home_slot"], unit["home_base"]["name"]),
                             (0, 11, "Assassin's Redoubt"))
            self.assertEqual(checkpoint["changed_units"], 63)

    def test_seeded_painted_hive_garrison_matches_its_native_home_slot(self):
        for seed in (1, 2, 3):
            output = self.outputs[f"classic-dogpile-home-slots-seed-{seed}"]
            view = output["painted_home_match"]
            self.assertEqual((view["checkpoint"], view["unit_id"], view["world_tile"], view["painted_home"]["label"]),
                             ("second-hive-incoming-call", "classic-unit:12", [3, 39], "SHENG-JI YANG BASE"))
            unit = output["checkpoints"][0]["units"][12]
            self.assertEqual((view["home_slot"], unit["home_base"]["name"].upper()),
                             (unit["home_slot"], view["painted_home"]["label"]))

    def test_projection_rejects_a_different_world_or_changed_observation(self):
        _, correction, legacy = next(self.stages())
        wrong_world = deepcopy(legacy)
        wrong_world["units"][50]["raw_moves_spent"] += 1
        with self.assertRaisesRegex(ProtocolError, "different legacy world"):
            corrected_world(wrong_world, correction)

        displaced = deepcopy(correction)
        displaced["units"][50], displaced["units"][51] = displaced["units"][51], displaced["units"][50]
        with self.assertRaisesRegex(ProtocolError, "original unit row"):
            corrected_world(legacy, displaced)

        fake_home = deepcopy(correction)
        fake_home["units"][50].update(home_slot=0, home_base={"id": legacy["bases"][0]["id"],
                                                              "name": legacy["bases"][0]["name"]})
        with self.assertRaisesRegex(ProtocolError, "observed home rows"):
            corrected_world(legacy, fake_home)


if __name__ == "__main__":
    unittest.main()
