"""Asset-free checks for the immutable SMAX base hurry traces."""

from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from economy import economy_hurry_original as hurry
from generate_economy_hurry import suite
from original import EXECUTABLE_SIZE
from protocol import canonical, fingerprint, probe_request


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/economy-hurry.json"
RECORD = HERE / "observations/smacx-gog-2.0-economy-hurry.json"


class HurryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.observed = validate_observations(cls.record, cls.suite)

    def test_determinism_and_fingerprints(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(suite(), suite())
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["contract"], hurry.ALGORITHM)
        self.assertEqual(self.record["reference"]["executable_sha256"], hurry.EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["adapter_sha256"], hurry.adapter_hash())
        self.assertEqual(fingerprint(self.record["observations"]),
                         "8a18cb69feab6df1262b3b7dcadab2c96bd2a18ca464c35f01912fb1dfd3a317")
        self.assertEqual(len({canonical(c["input"]) for c in self.suite["cases"]}), 1079)

    def test_all_transactions_and_quote_only_states(self):
        for case in self.suite["cases"]:
            values = case["input"]
            hurry.validate(values)
            row = self.observed[case["id"]]
            with self.subTest(case=case["id"]):
                fields = {"full_cost_energy", "target_minerals", "accumulated_minerals",
                          "energy_credits", "partial_hurry_flag"}
                self.assertEqual(row.keys(), fields)
                for key in fields - {"partial_hurry_flag"}:
                    self.assertIs(type(row[key]), int)
                    self.assertGreaterEqual(row[key], 0)
                payment = values["payment"]
                self.assertIs(row["partial_hurry_flag"], type(payment) is int)
                self.assertLessEqual(values["minerals"], row["accumulated_minerals"])
                self.assertLessEqual(row["accumulated_minerals"], row["target_minerals"])
                if payment is None:
                    self.assertEqual(row["energy_credits"], values["credits"])
                    self.assertEqual(row["accumulated_minerals"], values["minerals"])
                elif payment == "full":
                    self.assertEqual(row["accumulated_minerals"], row["target_minerals"])
                    self.assertEqual(values["credits"] - row["energy_credits"], row["full_cost_energy"])
                else:
                    self.assertEqual(values["credits"] - row["energy_credits"], min(payment, values["credits"]))

    def test_sensitive_boundaries_and_human_difficulty_matrix(self):
        for item, zero_quote in ((1, 960), (-7, 320), (-70, 1280)):
            self.assertEqual(self.observed[f"stock.{item}.0.100"]["full_cost_energy"], zero_quote)
            self.assertEqual(self.observed[f"stock.{item}.80.100"]["full_cost_energy"], 0)
        self.assertEqual([self.observed[f"stock.-70.{n}.100"]["full_cost_energy"] for n in (39, 40)],
                         [328, 160])
        for item in (1, -7, -106):
            quotes = {self.observed[f"human.{item}.{slot}.{difficulty}"]["full_cost_energy"]
                      for slot, difficulty in product(range(1, 8), range(6))}
            self.assertEqual(len(quotes), 1)

    def test_independent_base_window_full_and_partial_observations(self):
        for mode, suffix, open_action, paid_action in (
            ("partial", "", "open-hurry", "confirm-payment"),
            ("full", "-full", "open-quote", "confirm-full-payment"),
        ):
            ui_record = read_json(HERE / f"ui/observations/smacx-gog-2.0-first-city-hurry{suffix}.json")
            trace = ui_record["observations"][0]["output"]["trace"]
            identity = "id" if mode == "full" else "action"
            stages = {r[identity]: r for r in trace}
            row = self.observed[f"formers.{mode}"]
            self.assertEqual(row["full_cost_energy"], stages[open_action]["render"]["full_cost_energy"])
            self.assertEqual(row["accumulated_minerals"], stages[paid_action]["raw_minerals"])
            self.assertEqual(row["energy_credits"], stages[paid_action]["energy"]["1"])

    def test_adapter_rejects_bad_requests_and_wrong_executables_without_site_packages(self):
        source = self.suite["cases"][0]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "terranx.exe"

            def rejection(case, reason):
                request = canonical(probe_request({"version": 1, "cases": [case]}))
                run = subprocess.run([sys.executable, "-S", hurry.__file__, "--exe", str(path)],
                                     input=request, text=True, capture_output=True, check=False)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn(reason, run.stderr)
                self.assertEqual(run.stdout, "")

            rejection(dict(source, algorithm="unrecognized.v1"), "unknown hurry contract")
            for key, bad in (("cost_rows", True), ("industry", -9), ("payment", False),
                             ("voice_built", 0), ("item", -69), ("extra", 0)):
                with self.subTest(field=key):
                    rejection(dict(source, input={**source["input"], key: bad}),
                              "unexpected hurry" if key == "extra" else key)
            path.write_bytes(b"fixture")
            rejection(source, "unsupported executable: expected")
            with path.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            rejection(source, "unsupported executable SHA-256")


if __name__ == "__main__":
    unittest.main()
