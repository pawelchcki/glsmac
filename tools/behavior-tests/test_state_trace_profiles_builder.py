"""Asset-free state trace authoring, normalization and synthetic fixture checks."""

from copy import deepcopy
import unittest

from protocol import ProtocolError, fingerprint
from state_trace.domain_schemas import DOMAIN_NAMES
from state_trace.profiles.builder import build_checkpoint, build_snapshot, domain_digests, normalize_snapshot
from state_trace.profiles.golden_fixtures import boundary_examples, load_fixture, rejection_examples
from state_trace.schema import REQUIRED_STATE_FIELDS, validate_reference_output


def core_state():
    return {
        "turn": 1,
        "map": {"width": 4, "height": 2},
        "players": [{"id": "p2"}, {"id": "p1"}],
        "units": [{"id": name, "prototype": "scout", "x": index, "y": 0, "owner": "p2"}
                  for index, name in enumerate(("u2", "u1"))],
        "bases": [{"id": name, "population": index + 1, "x": index, "y": 1, "owner": "p1"}
                  for index, name in enumerate(("b2", "b1"))],
    }


class BuilderTests(unittest.TestCase):
    def test_detached_idempotent_normal_form_and_protocol_digests(self):
        state = core_state()
        state["tiles"] = {"b": {"z": [4, 1], "a": []}, "a": {}}
        before = deepcopy(state)
        result = build_snapshot(**state)
        self.assertEqual(normalize_snapshot(result), result)
        self.assertEqual(list(result), sorted(state))
        for field in ("players", "units", "bases"):
            self.assertEqual([row["id"] for row in result[field]],
                             sorted(row["id"] for row in state[field]))
        self.assertEqual(list(result["tiles"]), ["a", "b"])
        self.assertEqual(list(result["tiles"]["b"]), ["a", "z"])
        self.assertEqual(result["tiles"]["b"]["z"], [4, 1])
        digests = domain_digests(state)
        self.assertEqual(digests, {name: fingerprint(value) for name, value in result.items()})
        self.assertEqual(digests["map"], "2360f433246f315e0856c3ecea6511e36a7e982610bbccd56afe0f433986b493")
        self.assertEqual(domain_digests(result), digests)
        result["bases"][0]["population"] += 1
        self.assertEqual({name for name, digest in domain_digests(result).items() if digest != digests[name]},
                         {"bases"})
        result["tiles"]["b"]["z"].append(9)
        self.assertEqual(state, before)

    def test_absence_legacy_shapes_and_empty_event_intervals(self):
        core = build_snapshot(**core_state())
        self.assertEqual(set(core), set(REQUIRED_STATE_FIELDS))
        for domain in ("presentation", "combat_event", "probe_event"):
            with self.subTest(domain=domain):
                empty = {"schema": f"{domain}.v1", "events": []}
                state = build_snapshot(**core, **{domain: empty})
                self.assertEqual(state[domain], empty)
                self.assertEqual(set(domain_digests(state)) - set(domain_digests(core)), {domain})
        legacy = {"p2": {"science": 0}, "p1": {"science": 5}}
        self.assertEqual(normalize_snapshot({**core, "research": legacy})["research"], legacy)

    def test_checkpoint_retains_coverage_and_validates_ids(self):
        state = core_state()
        point = build_checkpoint("start", "initial", state)
        self.assertEqual(set(point), {"id", "after_action", "state"})
        self.assertEqual(point["state"], normalize_snapshot(state))
        coverage = {"presentation.timing": False, "units": True}
        later = build_checkpoint("later", "act", state, coverage=coverage)
        self.assertEqual(later["coverage"], coverage)
        coverage["presentation.timing"] = True
        self.assertFalse(later["coverage"]["presentation.timing"])
        state["players"][0]["id"] = "changed"
        self.assertEqual(point["state"]["players"], [{"id": "p1"}, {"id": "p2"}])
        for checkpoint, action, mask in (
            ("bad name", "initial", {}), ("p", "bad name", {}), ("p", [], {}),
            ("p", "act", {"units": 1}), ("p", "act", {1: False}),
            ("p", "act", {"presentation.timing": True}),
        ):
            with self.subTest(checkpoint=checkpoint, action=action, mask=mask), self.assertRaises(ProtocolError):
                build_checkpoint(checkpoint, action, core_state(), coverage=mask)

    def test_invalid_core_before_normalization(self):
        for path, invalid in (
            (("turn",), True), (("map", "width"), 0), (("players",), []),
            (("players", 0, "id"), "p1"), (("units", 0, "id"), "u1"),
            (("units", 0, "owner"), "absent"), (("units", 1, "x"), 1.0),
            (("units", 1, "prototype"), ""), (("bases", 0, "id"), "b1"),
            (("bases", 0, "owner"), "missing"), (("bases", 1, "population"), True),
        ):
            state = core_state()
            row = state
            for key in path[:-1]:
                row = row[key]
            row[path[-1]] = invalid
            with self.subTest(path=path, invalid=invalid), self.assertRaises(ProtocolError):
                build_snapshot(**state)

    def test_rejects_non_wire_values_in_open_fields(self):
        for invalid in ({1: "not a string key"}, (1, 2), float("nan"), float("inf"), object()):
            state = core_state()
            state["tiles"] = {"map": invalid}
            with self.subTest(value=invalid), self.assertRaisesRegex(ProtocolError, "tiles.map"):
                domain_digests(state)

    def test_domain_rejections_occur_before_canonicalization(self):
        tested = set()
        fixture = load_fixture()
        originals = {p["id"]: p["state"] for p in fixture["output"]["checkpoints"]}
        for label, checkpoint, malformed, fragment in rejection_examples():
            with self.subTest(label=label):
                with self.assertRaises(ProtocolError) as rejected:
                    normalize_snapshot(malformed, checkpoint)
                self.assertIn(fragment, str(rejected.exception))
                self.assertIn(checkpoint, str(rejected.exception))
                tested.update(name for name in DOMAIN_NAMES if malformed[name] != originals[checkpoint][name])
        self.assertEqual(tested, set(DOMAIN_NAMES))

    def test_allowed_wire_boundaries_survive_normalization(self):
        domains = set()
        for point, path, state in boundary_examples():
            with self.subTest(point=point, path=path):
                domain = path[0]
                domains.add(domain)
                self.assertEqual(normalize_snapshot(state, point)[domain], state[domain])
        self.assertEqual(domains, set(DOMAIN_NAMES))

    def test_each_field_in_the_tagged_fixture_rejects_an_incompatible_json_type(self):
        def fields(container, prefix):
            entries = container.items() if isinstance(container, dict) else enumerate(container)
            for key, value in entries:
                path = (*prefix, key)
                yield container, key, value, path
                if isinstance(value, (list, dict)):
                    yield from fields(value, path)

        for point in load_fixture()["output"]["checkpoints"]:
            state = point["state"]
            for domain in DOMAIN_NAMES:
                for parent, key, value, path in fields(state[domain], (domain,)):
                    with self.subTest(point=point["id"], path=path):
                        try:
                            parent[key] = [] if isinstance(value, dict) else {}
                            with self.assertRaises(ProtocolError):
                                normalize_snapshot(state, point["id"])
                        finally:
                            parent[key] = value

    def test_each_modern_profile_is_optional_and_rejects_the_wrong_tag(self):
        state = load_fixture()["output"]["checkpoints"][0]["state"]
        core = {name: state[name] for name in REQUIRED_STATE_FIELDS}
        for domain in DOMAIN_NAMES:
            with self.subTest(domain=domain):
                single = build_snapshot(**core, **{domain: state[domain]})
                self.assertEqual(single[domain], state[domain])
                self.assertEqual(set(single) - set(core), {domain})
                with self.assertRaisesRegex(ProtocolError, domain):
                    build_snapshot(**core, **{domain: {**state[domain], "schema": "unknown.v1"}})

    def test_ordered_arrays_and_mask_positions_affect_digests(self):
        states = {p["id"]: p["state"] for p in load_fixture()["output"]["checkpoints"]}
        for point, path in (
            ("screening", ("presentation", "events")),
            ("accord", ("diplomacy", "player_order")),
            ("works", ("social_engineering", "players", "amber", "models")),
            ("screening", ("research", "players", "amber", "owned_tech_ids")),
            ("works", ("workshop", "players", "amber", 0, "abilities")),
            ("bloom", ("ecology", "fungal_blooms")),
        ):
            with self.subTest(point=point, path=path):
                source = states[point]
                state = deepcopy(source)
                values = state
                for key in path:
                    values = values[key]
                if path[0] == "presentation":
                    i = next(i for i in range(len(values) - 1) if values[i]["at_ms"] == values[i + 1]["at_ms"])
                    values[i], values[i + 1] = values[i + 1], values[i]
                else:
                    values.reverse()
                self.assertEqual(normalize_snapshot(state)[path[0]], state[path[0]])
                self.assertNotEqual(domain_digests(state)[path[0]], domain_digests(source)[path[0]])


class GoldenProfileTests(unittest.TestCase):
    def test_wire_plan_and_all_domains_at_each_checkpoint(self):
        example = load_fixture()
        world = example["input"]["fixture"]["world"]
        opening = example["output"]["checkpoints"][0]
        self.assertEqual(opening["after_action"], "initial")
        self.assertEqual(normalize_snapshot(world), normalize_snapshot(opening["state"]))
        self.assertEqual({row["id"]: row["is_human"] for row in world["players"]},
                         {"amber": True, "indigo": False, "wild": False})
        rebuilt = []
        for point in example["output"]["checkpoints"]:
            with self.subTest(point=point["id"]):
                state = build_snapshot(**point["state"])
                self.assertEqual({name: state[name]["schema"] for name in DOMAIN_NAMES},
                                 {name: f"{name}.v1" for name in DOMAIN_NAMES})
                rebuilt.append(build_checkpoint(point["id"], point["after_action"], state))
        validated = validate_reference_output({"checkpoints": rebuilt}, example["input"])
        self.assertEqual([(p["id"], p["after_action"]) for p in validated],
                         [(p["id"], p["after_action"]) for p in example["input"]["checkpoints"]])
        example["output"]["checkpoints"][0]["state"]["players"].clear()
        self.assertTrue(load_fixture()["output"]["checkpoints"][0]["state"]["players"])

    def test_synthetic_world_transitions(self):
        states = {p["id"]: p["state"] for p in load_fixture()["output"]["checkpoints"]}

        def inventory(point, field):
            return {row["id"]: row for row in states[point][field]}

        combat = states["combat"]["combat_event"]["events"][0]
        self.assertEqual(combat["casualties"], ["skiff"])
        self.assertEqual(combat["attacker"], "kite")
        before = inventory("opening", "units")["kite"]
        after = inventory("combat", "units")["kite"]
        self.assertEqual(after["owner"], before["owner"])
        self.assertEqual((after["damage"], combat["damage"]["attacker"]), (1, 1))
        self.assertEqual((after["x"], after["y"], after["moves_remaining"]), (2, 0, 0))
        self.assertEqual(inventory("opening", "units").keys() - inventory("combat", "units").keys(), {"skiff"})
        self.assertEqual(inventory("works", "units").keys() - inventory("combat", "units").keys(), {"crawler"})
        self.assertEqual(inventory("combat", "bases")["kiln"]["project"], "Crawler")
        self.assertEqual(inventory("works", "bases")["kiln"]["project"], "Beacon")
        self.assertEqual(states["ballot"]["council"]["phase"], "voting")
        self.assertEqual(states["accord"]["council"]["phase"], "resolved")
        self.assertEqual(states["ballot"]["diplomacy"]["players"]["amber"]["treaty"], 0)
        diplomacy = states["accord"]["diplomacy"]
        self.assertEqual(diplomacy["players"]["amber"]["treaty"], 1 << diplomacy["player_order"].index("indigo"))
        probe = states["accord"]["probe_event"]["events"][0]
        self.assertEqual((probe["actor"], probe["target"], probe["success"]), ("needle", "jetty", True))
        self.assertEqual(inventory("bloom", "units").keys() - inventory("accord", "units").keys(), {"spore"})
        self.assertEqual(inventory("bloom", "units")["spore"]["owner"], "wild")
        blooms = states["bloom"]["ecology"]["fungal_blooms"]
        self.assertEqual(blooms, [{"x": 1, "y": 1}, {"x": 3, "y": 1}])
        for tile in blooms:
            key = f"{tile['x']},{tile['y']}"
            self.assertFalse(states["accord"]["tiles"][key]["fungus"])
            self.assertTrue(states["bloom"]["tiles"][key]["fungus"])

        events = [event for state in states.values() for event in state["presentation"]["events"]]
        self.assertEqual({event["channel"] for event in events},
                         {"window", "dialog", "widget", "audio", "video", "music", "animation"})
        self.assertEqual([event["kind"] for event in events if event["channel"] == "music"],
                         ["request", "start", "pause", "stop"])
        self.assertEqual([event["kind"] for event in events if event["channel"] == "animation"],
                         ["request", "start", "frame", "end"])


if __name__ == "__main__":
    unittest.main()
