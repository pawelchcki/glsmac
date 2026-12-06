"""Asset-free integrity, coverage and rejection checks for the design cost evidence."""

from copy import deepcopy
from itertools import combinations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from generate_world_design_costs import PROTOTYPE, UPGRADE, suite
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, canonical, fingerprint, probe_request
from world_rules import world_design_costs_original as adapter


ROOT = Path(__file__).parent
OBSERVATIONS_HASH = "4491eb135c325fc9e6a2883026fb81bc042c6ba18c960053bbecddc66535cf08"


class DesignCostTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/world-design-costs.json")
        cls.record = read_json(ROOT / "observations/smacx-gog-2.0-world-design-costs.json")
        cls.by_id = validate_observations(cls.record, cls.suite)

    def test_deterministic_unique_inputs_and_original_record(self):
        for _ in range(2):
            self.assertEqual(self.suite, suite())
        cases = probe_request(self.suite)["cases"]
        self.assertEqual(len({(c["algorithm"], fingerprint(c["input"])) for c in cases}), len(cases))
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((reference["engine"], reference["engine_version"]), ("unicorn", "2.1.4"))
        self.assertEqual({f["algorithm"] for f in reference["functions"]}, {PROTOTYPE, UPGRADE})
        self.assertEqual(fingerprint(self.record["observations"]), OBSERVATIONS_HASH)

    def test_input_and_output_domains(self):
        prototypes = []
        quotes = []
        for case in self.suite["cases"]:
            adapter.validate_case(case)
            output = self.by_id[case["id"]]
            if case["algorithm"] == PROTOTYPE:
                prototypes.append(case["input"])
                self.assertEqual(set(output), {"rows"})
                self.assertIs(type(output["rows"]), int)
                self.assertGreaterEqual(output["rows"], 1)
            else:
                quotes.append(case["input"])
                self.assertEqual(set(output), {"energy_credits"})
                self.assertIs(type(output["energy_credits"]), int)
                self.assertGreaterEqual(output["energy_credits"], 0)
                self.assertEqual(output["energy_credits"] % 10, 0)
        self.assertEqual((len(prototypes), len(quotes)), (951, 761))
        selected = {tuple(a["slot"] for a in p["abilities"]) for p in prototypes}
        self.assertEqual(selected, {(i,) for i in range(29)} | set(combinations(range(29), 2)))
        self.assertEqual({a["cost_code"] for p in prototypes for a in p["abilities"]}, set(range(-7, 9)))

    def test_recorded_witnesses(self):
        for slot in range(29):
            self.assertEqual(self.by_id[f"single-slot{slot}"], {"rows": 28})
        for case_id, rows in (("single-code0-triad0-r1-land0", 14),
                              ("single-code0-triad0-r1-land1", 18),
                              ("paired-codes0-8", 42), ("paired-codes8-0", 46),
                              ("missile-offense98-mode2-r4", 12), ("missile-offense99-mode2-r4", 7)):
            self.assertEqual(self.by_id[case_id], {"rows": rows})
        for case_id, credits in (("quote-slot63-rows7-built0-absent", 70),
                                 ("quote-slot64-rows7-built0-absent", 1320),
                                 ("quote-slot64-rows7-built1-rival", 70),
                                 ("quote-slot64-rows7-built1-owned", 30),
                                 ("quote-speed32-weapon32-armor32-absent", 910)):
            self.assertEqual(self.by_id[case_id], {"energy_credits": credits})

    def test_rejects_bad_inputs(self):
        prototype = self.suite["cases"][0]
        quote = next(c for c in self.suite["cases"] if c["algorithm"] == UPGRADE)
        original_ability = prototype["input"]["abilities"][0]
        for abilities in ([], [original_ability] * 2, [original_ability] * 3,
                          [original_ability | {"slot": 29}], [original_ability | {"slot": True}],
                          [original_ability | {"cost_code": -8}], [original_ability | {"land_surcharge": 1}],
                          [{"slot": 0}]):
            case = deepcopy(prototype)
            case["input"]["abilities"] = abilities
            with self.subTest(abilities=abilities), self.assertRaises(ProtocolError):
                adapter.validate_case(case)
        for template, path, value in ((prototype, ("components", "reactor"), 0),
                                      (prototype, ("components", "weapon_cost"), 1.0),
                                      (quote, ("target", "design_id"), quote["input"]["source"]["design_id"]),
                                      (quote, ("source", "chassis_speed"), 33),
                                      (quote, ("target", "stored_rows"), 256),
                                      (quote, ("target", "prototyped"), 0),
                                      (quote, ("nano_factory",), {"base_id": -1, "owner": 1}),
                                      (quote, ("nano_factory",), {"base_id": 0, "owner": False}),
                                      (quote, ("extra",), 42)):
            case = deepcopy(template)
            obj = case["input"]
            for key in path[:-1]:
                obj = obj[key]
            obj[path[-1]] = value
            with self.subTest(path=path, value=value), self.assertRaises(ProtocolError):
                adapter.validate_case(case)

    def test_cli_rejects_counterfeit_before_loading_emulator(self):
        request = {"version": 1, "cases": self.suite["cases"][:1]}
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "terranx.exe"
            with fake.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = subprocess.run([sys.executable, "-S", adapter.__file__, "--exe", str(fake)],
                                    input=canonical(request), capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256", result.stderr)


if __name__ == "__main__":
    unittest.main()
