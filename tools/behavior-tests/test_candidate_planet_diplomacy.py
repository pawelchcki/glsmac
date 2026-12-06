"""Unit tests for the clean-room C++23 planet-events & deep-diplomacy candidate probe harness."""

from copy import deepcopy
import os
from pathlib import Path
import shlex
import shutil
import sys
import unittest

import compare
import candidate_planet_diplomacy
from protocol import ProtocolError


DIRECTORY = Path(__file__).resolve().parent

PRIMARY_SUITES = (
    ("planet_events.native_capture.v1", "cases/planet-events-native.json", "observations/smacx-gog-2.0-planet-events-native.json"),
    ("planet_events.climate.v1", "cases/planet-events-climate.json", "observations/smacx-gog-2.0-planet-events-climate.json"),
    ("planet_events.pods.v1", "cases/planet-events-pods.json", "observations/smacx-gog-2.0-planet-events-pods.json"),
    ("planet_events.game_rules.v1", "cases/planet-events-rules.json", "observations/smacx-gog-2.0-planet-events-rules.json"),
    ("planet_events.stack_and_sensor.v1", "cases/planet-events-stacks.json", "observations/smacx-gog-2.0-planet-events-stacks.json"),
    ("diplomacy.bilateral_treaty_transitions.v1", "cases/diplomacy-deep-treaty.json", "observations/smacx-gog-2.0-diplomacy-deep-treaty.json"),
    ("diplomacy.negotiated_trade.v1", "cases/diplomacy-deep-trade.json", "observations/smacx-gog-2.0-diplomacy-deep-trade.json"),
    ("probe.field_quote_base_actions_and_theft_scan.v1", "cases/diplomacy-deep-probe.json", "observations/smacx-gog-2.0-diplomacy-deep-probe.json"),
    ("technology.acquisition_and_research.v1", "cases/diplomacy-deep-acquisition.json", "observations/smacx-gog-2.0-diplomacy-deep-acquisition.json"),
    ("diplomacy.council_agenda_votes_and_terms.v1", "cases/diplomacy-deep-council.json", "observations/smacx-gog-2.0-diplomacy-deep-council.json"),
)

HELDOUT_SUITE = (
    "cases/heldout-v2-planet-events.json",
    "observations/smacx-gog-2.0-heldout-v2-planet-events.json",
)


def _submode_key(algorithm, data):
    if algorithm == "planet_events.stack_and_sensor.v1":
        if data["operation"] == "placement":
            return f"placement:{data['mode']}"
        return data["operation"]
    if "mode" in data:
        return data["mode"]
    if "operation" in data:
        return data["operation"]
    if "query" in data:
        return data["query"]
    return "default"


class CandidatePlanetDiplomacyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {}
        cls.sub_examples = {}
        cls.suites = {}
        cls.observations = {}
        for algorithm, cases_rel, obs_rel in PRIMARY_SUITES:
            suite = compare.read_json(DIRECTORY / cases_rel)
            record = compare.read_json(DIRECTORY / obs_rel)
            cls.suites[algorithm] = suite["cases"]
            cls.observations[algorithm] = {row["id"]: row["output"] for row in record["observations"]}
            cls.examples[algorithm] = suite["cases"][0]["input"]
            for case in suite["cases"]:
                sub = _submode_key(algorithm, case["input"])
                cls.sub_examples.setdefault((algorithm, sub), case["input"])

        heldout_cases = compare.read_json(DIRECTORY / HELDOUT_SUITE[0])
        heldout_obs = compare.read_json(DIRECTORY / HELDOUT_SUITE[1])
        cls.heldout_cases = heldout_cases["cases"]
        cls.heldout_observations = {row["id"]: row["output"] for row in heldout_obs["observations"]}

    def test_all_ten_contracts_and_submodes_have_strict_field_validation(self):
        self.assertEqual(set(self.examples), set(candidate_planet_diplomacy.ALGORITHMS))
        for (algorithm, sub), data in self.sub_examples.items():
            with self.subTest(algorithm=algorithm, submode=sub):
                self.assertTrue(candidate_planet_diplomacy.encode_input(algorithm, data).endswith("\n"))
                extra = deepcopy(data)
                extra["unexpected"] = 0
                with self.assertRaises(ProtocolError):
                    candidate_planet_diplomacy.encode_input(algorithm, extra)
                missing = deepcopy(data)
                del missing[next(iter(missing))]
                with self.assertRaises(ProtocolError):
                    candidate_planet_diplomacy.encode_input(algorithm, missing)

    def test_integer_and_boolean_fields_reject_wrong_types(self):
        for algorithm, data in self.examples.items():
            for key, value in data.items():
                if type(value) is int:
                    for replacement in (False, True, float(value), str(value)):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement), self.assertRaises(ProtocolError):
                            candidate_planet_diplomacy.encode_input(algorithm, changed)
                elif type(value) is bool:
                    for replacement in (0, 1, "true", None):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement), self.assertRaises(ProtocolError):
                            candidate_planet_diplomacy.encode_input(algorithm, changed)

    def test_planet_events_domain_validation(self):
        native_algo = "planet_events.native_capture.v1"
        for key, val in (("faction", 8), ("triad", 3), ("moves_spent", 256), ("stack", []), ("seed", -1)):
            changed = deepcopy(self.examples[native_algo])
            changed[key] = val
            with self.subTest(algo=native_algo, key=key, val=val), self.assertRaises(ProtocolError):
                candidate_planet_diplomacy.encode_input(native_algo, changed)

        climate_algo = "planet_events.climate.v1"
        bad_op = deepcopy(self.examples[climate_algo])
        bad_op["operation"] = "unknown_op"
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(climate_algo, bad_op)

        pods_algo = "planet_events.pods.v1"
        bad_q = deepcopy(self.examples[pods_algo])
        bad_q["query"] = "unknown_query"
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(pods_algo, bad_q)
        leap = deepcopy(self.sub_examples[(pods_algo, "artifact_leap")])
        leap["weapon_rating"] = 256
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(pods_algo, leap)

        rules_algo = "planet_events.game_rules.v1"
        market = deepcopy(self.sub_examples[(rules_algo, "market")])
        market["relations"][0] = "vendetta"
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(rules_algo, market)
        ballot = deepcopy(self.sub_examples[(rules_algo, "ballot")])
        ballot["ballots"][0] = "abstain"
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(rules_algo, ballot)

        stacks_algo = "planet_events.stack_and_sensor.v1"
        site = deepcopy(self.sub_examples[(stacks_algo, "placement:site")])
        site["sensor"] = "three_away"
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(stacks_algo, site)

    def test_deep_diplomacy_domain_validation(self):
        treaty_algo = "diplomacy.bilateral_treaty_transitions.v1"
        seq = deepcopy(self.sub_examples[(treaty_algo, "default")])
        seq["steps"] = [{"operation": "unknown_step", "mask": 1, "reverse": False}]
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(treaty_algo, seq)

        trade_algo = "diplomacy.negotiated_trade.v1"
        gate = deepcopy(self.sub_examples[(trade_algo, "exchange_gate")])
        gate["rival"] = "SPARTANS"
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(trade_algo, gate)

        probe_algo = "probe.field_quote_base_actions_and_theft_scan.v1"
        field = deepcopy(self.sub_examples[(probe_algo, "field")])
        field["target_kind"] = "psi_ship"
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(probe_algo, field)

        tech_algo = "technology.acquisition_and_research.v1"
        grant = deepcopy(self.sub_examples[(tech_algo, "grant")])
        grant["tech"] = 89
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(tech_algo, grant)

        council_algo = "diplomacy.council_agenda_votes_and_terms.v1"
        purchase = deepcopy(self.sub_examples[(council_algo, "purchase")])
        purchase["relation"] = "war"
        with self.assertRaises(ProtocolError):
            candidate_planet_diplomacy.encode_input(council_algo, purchase)

    def test_unknown_contract_reports_unsupported_without_building(self):
        request = {"version": 1, "cases": [{"id": "unknown", "algorithm": "unknown.v1", "input": {}}]}
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_planet_diplomacy.py")])
        response = compare.run_probe(command, request)
        self.assertEqual(response["results"][0]["status"], "unsupported")

    def test_native_parity_and_state_isolation_across_all_eleven_suites(self):
        mixed_cases = []
        expected = []
        for algorithm, _, _ in PRIMARY_SUITES:
            suite_cases = self.suites[algorithm]
            obs = self.observations[algorithm]
            # Cover first, middle, last, every distinct sub-mode, and repeat first for isolation.
            selected = [suite_cases[0], suite_cases[len(suite_cases) // 2], suite_cases[-1]]
            seen_sub = set()
            for case in suite_cases:
                sub = _submode_key(algorithm, case["input"])
                if sub not in seen_sub:
                    seen_sub.add(sub)
                    selected.append(case)
            selected.append(suite_cases[0])
            for idx, case in enumerate(selected):
                mixed_cases.append({
                    "id": f"{algorithm}-{idx}",
                    "algorithm": algorithm,
                    "input": case["input"],
                })
                expected.append(obs[case["id"]])

        # Include held-out samples spanning every algorithm and sub-mode in heldout-v2-planet-events.json.
        seen_heldout = set()
        for case in self.heldout_cases:
            key = (case["algorithm"], _submode_key(case["algorithm"], case["input"]))
            if key not in seen_heldout:
                seen_heldout.add(key)
                mixed_cases.append({
                    "id": f"heldout-{case['id']}",
                    "algorithm": case["algorithm"],
                    "input": case["input"],
                })
                expected.append(self.heldout_observations[case["id"]])

        actual = candidate_planet_diplomacy.run_cases(mixed_cases, "native")
        self.assertEqual(actual, expected)

    def test_wasm_parity_matches_native(self):
        emxx = os.environ.get("EMXX", "em++")
        if not (shutil.which(emxx) and shutil.which("node")):
            msg = f"em++ ({emxx!r}) and node required for WASM parity test"
            if os.environ.get("REQUIRE_WASM_CANDIDATE_TESTS") == "1":
                self.fail(msg)
            self.skipTest(msg)
        sample_cases = [self.suites[algo][0] for algo, _, _ in PRIMARY_SUITES]
        native = candidate_planet_diplomacy.run_cases(sample_cases, "native")
        wasm = candidate_planet_diplomacy.run_cases(sample_cases, "wasm")
        self.assertEqual(wasm, native)


if __name__ == "__main__":
    unittest.main()
