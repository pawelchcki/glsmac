"""Verify the original Fusion Reactor fixture, geometry, and committed design."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_fusion_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-fusion-reactor.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-fusion-reactor.json"


class WorkshopFusionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(record, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}
        cls.repeat = record["repeat"]

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_repeat_count_and_starting_fusion_technology(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 16)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.points.values()), 155)
        human, = [p for p in self.output["world"]["players"] if p["is_human"]]
        self.assertEqual((human["id"], human["owned_tech_ids"]), (1, [6, 10]))
        self.assertEqual(self.points["open-workshop"]["draft"]["reactor_id"], 2)

    def test_picker_exposes_both_named_choices_and_keeps_two_silhouettes(self):
        opened = self.elements("open-picker")
        self.assertEqual(opened["picker-frame"]["bounds"], [239, 168, 784, 546])
        self.assertEqual([opened[f"reactor-{i}"]["bounds"] for i in range(4)], [
            [243, 172, 348, 263], [351, 172, 456, 263], [459, 172, 564, 263], [567, 172, 672, 263],
        ])
        self.assertEqual(opened["reactor-0-name"]["label"], "FISSION PLANT")
        self.assertEqual(opened["reactor-0-value"]["label"], "1")
        self.assertEqual(opened["reactor-1-name"]["label"], "FUSION REACTOR")
        self.assertEqual(opened["reactor-1-name"]["bounds"], [359, 176, 448, 183])
        self.assertEqual(opened["reactor-1-value"]["label"], "2")
        self.assertEqual(opened["reactor-1-value"]["bounds"], [446, 250, 453, 259])
        self.assertIsNone(opened["reactor-2"]["label"])
        self.assertIsNone(opened["reactor-3"]["label"])
        self.assertEqual(opened["reactor-2-art"]["bounds"], [497, 192, 525, 242])

    def test_fusion_hover_and_escape_preserve_fission_draft(self):
        opened = self.elements("reopen-on-fission")
        hovered = self.elements("hover-fusion")
        self.assertTrue(opened["reactor-0"]["highlighted"])
        self.assertTrue(hovered["reactor-0"]["selected"])
        self.assertFalse(hovered["reactor-0"]["highlighted"])
        self.assertTrue(hovered["reactor-1"]["highlighted"])
        self.assertFalse(hovered["reactor-1"]["selected"])
        self.assertEqual(self.points["cancel-fusion"]["draft"], self.points["choose-fission"]["draft"])
        self.assertEqual(self.elements("cancel-fusion"), self.elements("choose-fission"))
        self.assertEqual(self.elements("reopen-before-fusion"), opened)

    def test_fission_and_fusion_change_the_quote_and_preview_stats(self):
        fission = self.elements("choose-fission")
        fusion = self.elements("choose-fusion")
        self.assertEqual(fission["reactor-card"]["bounds"], [675, 172, 780, 263])
        self.assertEqual(fusion["reactor-card"]["bounds"], fission["reactor-card"]["bounds"])
        self.assertEqual((fission["reactor-power"]["label"], fusion["reactor-power"]["label"]), ("POWER 1", "POWER 2"))
        self.assertEqual((fission["design-stats"]["label"], fusion["design-stats"]["label"]), ("1-1-1", "1-1-1*2"))
        self.assertEqual(fission["material-quote"]["label"], "COST: 8")
        self.assertEqual(fusion["material-quote"]["label"], "COST: 24")
        self.assertEqual(fusion["reactor-name"]["bounds"], [683, 237, 772, 244])
        self.assertIsNone(self.points["choose-fusion"]["design"])
        self.assertEqual(self.elements("reopen-on-fusion"), self.elements("open-picker"))

    def test_apply_writes_the_fusion_design_and_reselect_restores_its_paint(self):
        self.assertIsNone(self.points["dismiss-picker"]["design"])
        design = self.points["apply"]["design"]
        self.assertEqual(design, contract.DESIGN)
        self.assertEqual(self.points["reopen-workshop"]["draft"]["slot"], 65)
        self.assertEqual(self.points["reselect-design"]["draft"]["slot"], 64)
        self.assertEqual(self.points["reselect-design"]["design"], design)
        self.assertEqual(self.points["close"]["design"], design)
        self.assertEqual(self.elements("reselect-design"), self.elements("apply"))

    def test_rejects_wrong_committed_reactor_and_hidden_glyph(self):
        for change in ("native-reactor", "hidden-glyph"):
            with self.subTest(change=change):
                output = deepcopy(self.output)
                committed = next(p for p in output["trace"] if p["action"] == "apply")
                if change == "native-reactor":
                    committed["design"]["reactor_id"] = 1
                else:
                    name = next(e for e in committed["locations"]["elements"] if e["id"] == "reactor-name")
                    name["bounds"] = [8, 8, 9, 9]
                with self.assertRaises(ProtocolError):
                    contract.validate_output(output)


if __name__ == "__main__":
    unittest.main()
