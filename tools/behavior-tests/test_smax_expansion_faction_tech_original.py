"""Asset-free checks for Data Angels propagation and Cybernetic capture decisions."""

from collections import Counter
import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from economy import blocks
from protocol import ProtocolError, fingerprint
from generate_smax_expansion_factions import technology_cases
from smax_expansion import faction_tech


ROOT = Path(__file__).resolve().parent


class FactionTechTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/smax-expansion-factions.json")
        cls.record = read_json(ROOT / "observations/smacx-gog-2.0-smax-expansion-factions.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_subset_matches_independent_repeat_two_recording(self):
        cases = list(technology_cases())
        subset = [c for c in self.suite["cases"] if c["input"]["operation"].startswith("tech_")]
        self.assertEqual(cases, subset)
        self.assertEqual(Counter(c["input"]["operation"] for c in cases),
                         {"tech_share": 370, "tech_conquest": 496})
        self.assertEqual(self.record["repeat"], 2)
        ids = {c["id"] for c in cases}
        evidence = [row for row in self.record["observations"] if row["id"] in ids]
        self.assertEqual(fingerprint(evidence),
                         "9fa0bdbf005263ded2a2eb3bf46c83d7e7fcdedb781f813484eb48aa6c49df06")
        for module, digest in (
                (faction_tech, "17b686961adb1b349bfa4b68ed2a56727b7ecc2c5efde8027c86ae9584aab42d"),
                (blocks, "a57e5a6ea40e95ce25fa3b4d86c54fea9937c7ccde2381ade5276598c65d501b")):
            self.assertEqual(hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(), digest)

    def test_threshold_ownership_and_directed_access(self):
        for case_id, counted, grant, tech in (
                ("tech-share-contact-6-8-3", 3, True, 80),
                ("tech-share-contact-6-2-3", 2, False, 80),
                ("tech-share-offices-30-2-6--1", 3, True, 87),
                ("tech-share-offices-30-12-6--1", 2, False, 87),
                ("tech-share-offices-30-2-2--1", 0, False, 87),
                ("tech-share-offices-30-254-6-6", 4, True, 87),
                ("tech-share-offices-254-0--1-6", None, False, 87),
                ("tech-share-rules-0-1-1", None, False, 0),
                ("tech-share-rules-3-0-1", 4, True, 0),
                ("tech-share-rules-3-1-0", 4, True, 0),
                ("tech-share-rules-3-1-1", 0, False, 0)):
            with self.subTest(case_id=case_id):
                call = {"recipient": 6, "tech": tech, "source": -2, "sharing_flag": 1}
                self.assertEqual(self.outputs[case_id], {"counted_owners": counted,
                                                         "share_call": call if grant else None})

    def test_first_conquest_call_and_research_credits(self):
        for case_id, research, args in (
                ("tech-conquest-slots-1-7-0-0", 31, None),
                ("tech-conquest-slots-7-2-0-1", 17, (7, 2, 1)),
                ("tech-conquest-slots-2-7-1-0", 17, (2, 7, 1)),
                ("tech-conquest-slots-2-7-1-1", 17, (2, 7, 1)),
                ("tech-conquest-inventory-2-7", 22, None),
                ("tech-conquest-inventory-15-15", 17, None),
                ("tech-conquest-credit-64-180", 2973, None)):
            call = dict(zip(("captor", "victim", "mode"), args)) if args else None
            self.assertEqual(self.outputs[case_id], {"research": research, "steal_call": call}, case_id)

    def test_rejects_bad_roles_masks_and_interchangeable_flags(self):
        samples = {c["input"]["operation"]: c["input"] for c in technology_cases()}
        for operation, patch in (
                ("tech_share", {"source": 0}), ("tech_share", {"owners": 0}),
                ("tech_share", {"source": 6, "recipient": 6}),
                ("tech_share", {"aliens": 3}), ("tech_share", {"guild_owner": 0}),
                ("tech_share", {"pacts": 256}), ("tech_share", {"governor": 8}),
                ("tech_share", {"threshold": 8}), ("tech_share", {"expansion": 1}),
                ("tech_conquest", {"victim": 7, "captor": 7}),
                ("tech_conquest", {"population": 0}), ("tech_conquest", {"victim_techs": 16}),
                ("tech_conquest", {"tech_ranking": True}), ("tech_conquest", {"techshare": True})):
            with self.subTest(operation=operation, patch=patch), self.assertRaises(ProtocolError):
                faction_tech.validate(samples[operation] | patch)


if __name__ == "__main__":
    unittest.main()
