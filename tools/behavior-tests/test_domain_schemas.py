"""Asset-free optional world-domain wire tests, using synthetic state only."""

from copy import deepcopy
import unittest

from protocol import ProtocolError
from state_trace.compare import compare_outputs
from state_trace.comparison_audit import audit_outputs
from state_trace.domain_schemas import DOMAIN_NAMES
from state_trace.schema import validate_output, validate_reference_output

PLAYERS = ("human", "ai")
CASE = {"fixture": {"kind": "synthetic"}, "actions": [{"id": "turn", "kind": "end-turn"}]}


def by_player(row):
    return {player: deepcopy(row) for player in PLAYERS}


def observation(domains=None, coverage=None):
    state = {"turn": 1, "map": {"width": 4, "height": 4},
             "players": [{"id": player} for player in PLAYERS], "units": [],
             "bases": [{"id": "home", "owner": "ai", "x": 1, "y": 2, "population": 1}]}
    state.update(domains or {})
    return {"checkpoints": [{"id": "done", "after_action": "turn", "state": state,
                             "coverage": coverage or {}}]}


def profiles():
    relations = {}
    for owner in PLAYERS:
        peer = next(player for player in PLAYERS if player != owner)
        peer_bit = 1 << PLAYERS.index(peer)
        relations[owner] = {"relations": {peer: {"friction": -1, "commerce": 2}},
                            "pact": 0, "treaty": peer_bit, "vendetta": 0,
                            "truce": 0, "commlink": peer_bit, "infiltrator": 0}
    allocation = {"econ": 40, "psych": 10, "labs": 50}
    design = dict(slot=3, chassis=1, weapon=1, armor=1, reactor=1, abilities=[1, 4],
                  prototyped=True, obsolete=False)
    battle = dict(attacker="attacking-unit", defender="lost-unit", domain="sea",
                  odds={"attacker": 3, "defender": 2}, modifiers={"attacker": {}, "defender": {"terrain": 25}},
                  damage={"attacker": 1, "defender": 10}, casualties=["lost-unit"],
                  retreat=None, artillery=False, psi=False, air=False, naval=True)
    event = dict(actor="probe-unit", target="home", action="infiltrate", energy_cost=0,
                 morale=2, success=True, caught=False, escaped=True)
    view = [
        dict(channel="window", id="council", at_ms=0, kind="open", text="Planetary Council"),
        dict(channel="dialog", id="ballot", at_ms=3, kind="open", text="Cast vote"),
        dict(channel="widget", id="yes", at_ms=3, kind="update", text="Yes", focused=True, selected=True),
        *[dict(channel=channel, id=channel, at_ms=5, kind="request", source="test-asset")
          for channel in ("audio", "video", "music")],
        dict(channel="animation", id="ballot-fade", source="fade", at_ms=9,
             kind="frame", frame=1, duration_ms=20),
        dict(channel="dialog", id="ballot", at_ms=20, kind="close", text=""),
    ]
    values = {
        "diplomacy": dict(player_order=list(PLAYERS), players=relations, sunspots_turns=3),
        "council": dict(phase="voting", governor="human", winner=None, proposal="governor",
                        seats={"human": {"weight": 4, "vote": "human"}, "ai": {"weight": 2, "vote": None}},
                        cooldowns={"governor": 7}),
        "social_engineering": dict(players=by_player(dict(models=[1, 1, 0, 0], ratings=list(range(-5, 6)),
                                                          allocation=allocation, credits=40, upkeep=1))),
        "research": dict(players=by_player(dict(target_id=-1, accumulated=4, owned_tech_ids=[3, 5],
                                                mode="blind", available_tech_ids=[7]))),
        "workshop": dict(players={"human": [], "ai": [design]}),
        "combat_event": dict(events=[battle]),
        "probe_event": dict(events=[event]),
        "ecology": dict(cities={"home": {"eco_damage": 3}}, players=by_player({"clean_minerals": 16}),
                        global_warming_steps=2, sea_level_steps=-1, fungal_blooms=[{"x": 1, "y": 1}]),
        "presentation": dict(events=view),
    }
    return {name: {"schema": name + ".v1", **payload} for name, payload in values.items()}


class DomainTests(unittest.TestCase):
    def test_validate_all_domains_without_modifying_input(self):
        values = profiles()
        self.assertEqual(set(values), set(DOMAIN_NAMES))
        output = observation(values, {name: True for name in values})
        before = deepcopy(output)
        self.assertEqual(validate_reference_output(output, CASE), output["checkpoints"])
        self.assertEqual(output, before)
        self.assertEqual(compare_outputs(output, before, CASE)["status"], "matched")

    def test_empty_event_interval_and_optional_unknown_extensions(self):
        for domain in ("presentation", "combat_event", "probe_event"):
            with self.subTest(domain=domain):
                output = observation({domain: {"schema": domain + ".v1", "events": []}})
                self.assertEqual(compare_outputs(output, output, CASE)["status"], "matched")
        for extensions in ({}, {"future_extension": {"arbitrary": []}}):
            validate_reference_output(observation(extensions), CASE)

    def test_typed_domains_require_tag_fields_and_objects(self):
        for domain, payload in profiles().items():
            for value in (None, [], {}, {"garbage": 1}, {**payload, "schema": domain + ".v2"},
                          {**payload, "schema": []}, {**payload, "unexpected": True}):
                with self.subTest(domain=domain, value=value), self.assertRaisesRegex(ProtocolError, domain):
                    validate_output(observation({domain: value}), CASE)
            for field in payload:
                missing = {key: value for key, value in payload.items() if key != field}
                with self.subTest(domain=domain, missing=field), self.assertRaisesRegex(ProtocolError, domain):
                    validate_output(observation({domain: missing}), CASE)

    def test_malformed_nested_records(self):
        wrong = [
            ("diplomacy", ("player_order",), ["ai", "ai"]),
            ("diplomacy", ("players", "human", "truce"), True),
            ("diplomacy", ("players", "ai", "pact"), 4),
            ("diplomacy", ("players", "ai", "infiltrator"), -1),
            ("diplomacy", ("players", "ai", "relations"), {}),
            ("diplomacy", ("players", "ai", "relations", "human", "commerce"), 1.0),
            ("diplomacy", ("sunspots_turns",), -1),
            ("council", ("phase",), "invented"),
            ("council", ("winner",), "absent"),
            ("council", ("governor",), []),
            ("council", ("proposal",), ""),
            ("council", ("seats",), {"unknown": {"weight": 0, "vote": "abstain"}}),
            ("council", ("seats", "ai", "vote"), {}),
            ("council", ("seats", "ai", "weight"), True),
            ("council", ("cooldowns", "governor"), -1),
            ("social_engineering", ("players", "ai", "models"), [1] * 3),
            ("social_engineering", ("players", "ai", "ratings"), [1] * 12),
            ("social_engineering", ("players", "ai", "allocation", "econ"), 101),
            ("social_engineering", ("players", "ai", "allocation"), {"econ": 0, "labs": 100}),
            ("social_engineering", ("players", "ai", "credits"), "20"),
            ("social_engineering", ("players", "ai", "upkeep"), -1),
            ("research", ("players", "ai", "accumulated"), True),
            ("research", ("players", "ai", "target_id"), -2),
            ("research", ("players", "ai", "owned_tech_ids"), [2, 2]),
            ("research", ("players", "ai", "available_tech_ids"), ["3"]),
            ("research", ("players", "ai", "mode"), False),
            ("workshop", ("players", "ai", 0, "slot"), True),
            ("workshop", ("players", "ai", 0, "chassis"), -1),
            ("workshop", ("players", "ai", 0, "abilities"), [1, 1]),
            ("workshop", ("players", "ai", 0, "prototyped"), 0),
            ("combat_event", ("events", 0, "attacker"), "lost-unit"),
            ("combat_event", ("events", 0, "defender"), ""),
            ("combat_event", ("events", 0, "domain"), []),
            ("combat_event", ("events", 0, "odds"), {"attacker": 0, "defender": 0}),
            ("combat_event", ("events", 0, "modifiers", "defender", "terrain"), 0.5),
            ("combat_event", ("events", 0, "damage", "attacker"), -1),
            ("combat_event", ("events", 0, "retreat"), "lost-unit"),
            ("combat_event", ("events", 0, "casualties"), [{}]),
            ("combat_event", ("events", 0, "artillery"), 0),
            ("probe_event", ("events", 0, "actor"), None),
            ("probe_event", ("events", 0, "action"), ""),
            ("probe_event", ("events", 0, "energy_cost"), -1),
            ("probe_event", ("events", 0, "morale"), True),
            ("probe_event", ("events", 0, "caught"), 0),
            ("ecology", ("cities",), {}),
            ("ecology", ("cities", "home", "eco_damage"), -1),
            ("ecology", ("players", "ai", "clean_minerals"), None),
            ("ecology", ("sea_level_steps",), "0"),
            ("ecology", ("fungal_blooms", 0, "x"), False),
            ("presentation", ("events", 0, "channel"), {}),
            ("presentation", ("events", 0, "text"), 0),
            ("presentation", ("events", 2, "focused"), 1),
            ("presentation", ("events", 3, "kind"), "frame"),
            ("presentation", ("events", 5, "source"), None),
            ("presentation", ("events", 6, "frame"), -1),
            ("presentation", ("events", 6, "duration_ms"), 0.5),
            ("presentation", ("events", 7, "at_ms"), 8),
        ]
        for domain, path, bad in wrong:
            with self.subTest(domain=domain, path=path, bad=bad):
                value = profiles()[domain]
                row = value
                for key in path[:-1]:
                    row = row[key]
                row[path[-1]] = bad
                with self.assertRaisesRegex(ProtocolError, domain):
                    validate_reference_output(observation({domain: value}), CASE)

    def test_every_faction_is_required_and_slots_do_not_repeat(self):
        for domain in ("diplomacy", "research", "social_engineering", "workshop", "ecology"):
            for action in ("drop", "extra"):
                value = profiles()[domain]
                if action == "drop":
                    del value["players"]["ai"]
                else:
                    value["players"]["other"] = value["players"]["ai"]
                with self.subTest(domain=domain, action=action), self.assertRaisesRegex(ProtocolError, domain):
                    validate_output(observation({domain: value}), CASE)
        value = profiles()["workshop"]
        value["players"]["ai"] *= 2
        with self.assertRaisesRegex(ProtocolError, "duplicate design slot"):
            validate_output(observation({"workshop": value}), CASE)

    def test_comparison_paths_unsupported_and_invalid_evidence(self):
        expected = observation(profiles())
        actual = deepcopy(expected)
        actual["checkpoints"][0]["state"]["research"]["players"]["ai"]["accumulated"] += 1
        result = compare_outputs(expected, actual, CASE)
        self.assertEqual(result["status"], "mismatched")
        self.assertEqual(result["first_divergent_checkpoint"], "done")
        self.assertIn("research", result["first_path"])
        self.assertIn("accumulated", result["first_path"])
        audit = audit_outputs(expected, actual, CASE)
        player_domains = audit["checkpoints"][0]["players"]["ai"]["domains"]
        self.assertEqual(player_domains["research"]["difference_count"], 1)
        actual["checkpoints"][0]["state"]["research"]["players"]["ai"]["accumulated"] = True
        for left, right in ((actual, expected), (expected, actual)):
            with self.assertRaisesRegex(ProtocolError, "research.*accumulated"):
                compare_outputs(left, right, CASE)
        for domain in DOMAIN_NAMES:
            for name in (domain, domain + ".detail"):
                with self.subTest(name=name), self.assertRaisesRegex(ProtocolError, domain):
                    validate_output(observation(coverage={name: True}), CASE)
            gap = observation(coverage={domain: False})
            self.assertEqual(compare_outputs(observation(), gap, CASE)["status"], "unsupported")
            with self.assertRaisesRegex(ProtocolError, "unobserved"):
                validate_reference_output(gap, CASE)

    def test_historical_research_and_native_life(self):
        legacy = by_player({"owned_tech_ids": [1], "target_id": -1, "accumulated": 0})
        output = observation({"research": legacy})
        roster = output["checkpoints"][0]["state"]["players"]
        roster.append({"id": "player:0", "faction": "NATIVE LIFE"})
        validate_reference_output(output, CASE)
        roster[-1]["faction"] = "OTHER"
        with self.assertRaisesRegex(ProtocolError, "research"):
            validate_reference_output(output, CASE)
        roster.pop()
        legacy["ai"]["accumulated"] = True
        with self.assertRaisesRegex(ProtocolError, "research"):
            validate_reference_output(output, CASE)

    def test_historical_player_named_schema(self):
        output = observation({"research": {"human": {"science": 1}, "schema": {"science": 2}}})
        output["checkpoints"][0]["state"]["players"][1]["id"] = "schema"
        output["checkpoints"][0]["state"]["bases"][0]["owner"] = "schema"
        validate_reference_output(output, CASE)
