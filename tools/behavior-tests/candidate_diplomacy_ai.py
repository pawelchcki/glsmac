#!/usr/bin/env python3
"""Run clean-room GLSMAC diplomacy, probe, council, AI design, score, and ZoC rules."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, decode_json, load_request, write_response


ALGORITHMS = (
    "probe.base_mind_control_price.v1",
    "diplomacy.council_votes_and_eligibility.v1",
    "diplomacy.friction_mood_patience.v1",
    "probe.morale_and_mission_rates.v1",
    "diplomacy.two_party_atrocity.v1",
    "ai.design_weapon_budget.v1",
    "ai.design_armor_budget.v1",
    "ai.design_pick_chassis.v1",
    "ai.design_best_reactor.v1",
    "faction.score_and_rankings.v1",
    "map.zone_of_control.v1",
)
ALGORITHM_SET = frozenset(ALGORITHMS)

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent.parent

STATE_MAP = {"normal": 0, "riots": 1, "golden_age": 2}
BUYER_REL_MAP = {"none": 0, "treaty": 1, "pact": 2, "pact_treaty": 3}
GRIEVANCE_MAP = {"none": 0, "revenge": 1, "atrocity": 2, "both": 3}
HUMANS_MAP = {"neither": 0, "buyer": 1, "target": 2, "both": 3}
PLAN_MAP = {"offense": 0, "combat": 1, "defense": 2}
MATRIX_MAP = {"absent": 0, "own": 1, "rival": 2}
TARGET_BASE_MAP = {"none": 0, "ordinary": 1, "covert_ops": 2}
ATROCITY_EVENT_MAP = {"ordinary": 0, "major": 1}
ASCENT_MAP = {"none": 0, "home": 1, "rival": 2}
SCORE_REL_MAP = {"none": 0, "pact": 1, "submitted": 2}
OBJECTIVE_MAP = {"marked": 0, "population": 1, "technology": 2, "credits": 3}
ZOC_REL_MAP = {"none": 0, "pact": 1, "treaty": 2, "vendetta": 3}


def fields(data, required):
    if not isinstance(data, dict) or set(data) != set(required):
        raise ProtocolError(f"expected input fields {sorted(required)}")


def integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ProtocolError(f"expected integer in [{minimum}, {maximum}]")
    return value


def boolean(value):
    if type(value) is not bool:
        raise ProtocolError("expected boolean value")
    return int(value)


def choice(value, mapping):
    if not isinstance(value, str) or value not in mapping:
        raise ProtocolError(f"expected one of {sorted(mapping)}")
    return mapping[value]


def encode_known_techs(values):
    if not isinstance(values, list) or len(values) > 89:
        raise ProtocolError("expected list of at most 89 known technologies")
    seen = set()
    out = [len(values)]
    for item in values:
        tech_id = integer(item, 0, 88)
        if tech_id in seen:
            raise ProtocolError("duplicate known technology id")
        seen.add(tech_id)
        out.append(tech_id)
    return out


def encode_mind_control_price(data):
    fields(data, {
        "population", "facilities", "stapled", "former_buyer", "state",
        "relations", "grievance", "humans", "target_difficulty",
        "target_credits", "target_market_cost", "buyer_mind_control_total",
        "buyer_commerce_bonus", "target_commerce_bonus", "flat_map",
        "hq", "garrison",
    })
    facs = data["facilities"]
    if not isinstance(facs, list) or len(facs) > 3:
        raise ProtocolError("invalid facilities list")
    valid_facs = {"genejack", "creche", "punishment"}
    seen_facs = set()
    for fac in facs:
        if not isinstance(fac, str) or fac not in valid_facs or fac in seen_facs:
            raise ProtocolError("invalid or duplicate facility")
        seen_facs.add(fac)

    hq = data["hq"]
    if hq is None:
        hq_tokens = [0]
    else:
        if not isinstance(hq, list) or len(hq) != 2:
            raise ProtocolError("hq must be null or [x, y]")
        hx = integer(hq[0], 0, 63)
        hy = integer(hq[1], 0, 31)
        if hx % 2 != hy % 2:
            raise ProtocolError("hq coordinates must have equal parity")
        hq_tokens = [1, hx, hy]

    garrison = data["garrison"]
    if not isinstance(garrison, list) or len(garrison) > 64:
        raise ProtocolError("invalid garrison list")
    g_tokens = [len(garrison)]
    for unit in garrison:
        fields(unit, {"plan", "encrypted"})
        g_tokens.extend([choice(unit["plan"], PLAN_MAP), boolean(unit["encrypted"])])

    tokens = [
        "mind_control_price",
        integer(data["population"], 1, 127),
        int("genejack" in seen_facs),
        int("creche" in seen_facs),
        int("punishment" in seen_facs),
        boolean(data["stapled"]),
        boolean(data["former_buyer"]),
        choice(data["state"], STATE_MAP),
        choice(data["relations"], BUYER_REL_MAP),
        choice(data["grievance"], GRIEVANCE_MAP),
        choice(data["humans"], HUMANS_MAP),
        integer(data["target_difficulty"], 0, 5),
        integer(data["target_credits"], 0, 1_000_000),
        integer(data["target_market_cost"], 0, 1_000_000),
        integer(data["buyer_mind_control_total"], 0, 1_000_000),
        integer(data["buyer_commerce_bonus"], 0, 100),
        integer(data["target_commerce_bonus"], 0, 100),
        boolean(data["flat_map"]),
        *hq_tokens,
        *g_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_council(data):
    fields(data, {
        "bases", "empath_guild_base", "clinical_immortality_base",
        "expansion", "aliens", "living", "vote_rules",
    })
    bases = data["bases"]
    if not isinstance(bases, list) or len(bases) > 64:
        raise ProtocolError("invalid bases list")
    base_tokens = [len(bases)]
    for pair in bases:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ProtocolError("each base must be [owner, population]")
        base_tokens.extend([integer(pair[0], 1, 7), integer(pair[1], 1, 127)])

    max_idx = len(bases) - 1
    eg = integer(data["empath_guild_base"], -1, max_idx)
    ci = integer(data["clinical_immortality_base"], -1, max_idx)
    exp = boolean(data["expansion"])

    def faction_mask(items, label):
        if not isinstance(items, list) or len(items) > 7:
            raise ProtocolError(f"invalid {label} list")
        mask = 0
        for f in items:
            slot = integer(f, 1, 7)
            if mask & (1 << slot):
                raise ProtocolError(f"duplicate faction in {label}")
            mask |= (1 << slot)
        return mask

    alien_mask = faction_mask(data["aliens"], "aliens")
    living_mask = faction_mask(data["living"], "living")

    rules = data["vote_rules"]
    if not isinstance(rules, list) or len(rules) > 7:
        raise ProtocolError("invalid vote_rules list")
    seen_factions = set()
    rule_tokens = [len(rules)]
    for row in rules:
        fields(row, {"faction", "multipliers"})
        f = integer(row["faction"], 1, 7)
        if f in seen_factions:
            raise ProtocolError("duplicate faction in vote_rules")
        seen_factions.add(f)
        mults = row["multipliers"]
        if not isinstance(mults, list) or len(mults) > 16:
            raise ProtocolError("invalid vote multipliers")
        rule_tokens.extend([f, len(mults), *(integer(m, -1, 16) for m in mults)])

    tokens = [
        "council_votes", *base_tokens, eg, ci, exp, alien_mask, living_mask, *rule_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_friction(data):
    fields(data, {
        "owner", "partner", "cache_owner", "cache_partner",
        "friction", "cached", "status", "reverse_status", "deltas",
    })
    owner = integer(data["owner"], 1, 7)
    partner = integer(data["partner"], 1, 7)
    if owner == partner:
        raise ProtocolError("owner and partner must be distinct")
    deltas = data["deltas"]
    if not isinstance(deltas, list) or not 1 <= len(deltas) <= 32:
        raise ProtocolError("expected 1..32 deltas")
    tokens = [
        "friction_mood_patience",
        owner,
        partner,
        integer(data["cache_owner"], -1, 7),
        integer(data["cache_partner"], -1, 7),
        integer(data["friction"], 0, 20),
        integer(data["cached"], -1000, 1000),
        integer(data["status"], 0, 0xFFFFFFFF),
        integer(data["reverse_status"], 0, 0xFFFFFFFF),
        len(deltas),
        *(integer(d, -1000, 1000) for d in deltas),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_probe_morale(data):
    fields(data, {
        "actor", "target", "unit_morale", "actor_probe", "target_probe",
        "telepathic_matrix", "technologies", "target_base",
        "algorithmic_enhancement", "hunter_seeker", "risk",
    })
    actor = integer(data["actor"], 1, 7)
    target = integer(data["target"], 1, 7)
    if actor == target:
        raise ProtocolError("actor and target must be distinct")
    techs = data["technologies"]
    if not isinstance(techs, list) or len(techs) > 89:
        raise ProtocolError("invalid technologies list")
    seen = set()
    tech_tokens = [len(techs)]
    for row in techs:
        fields(row, {"id", "improves_probe", "owners", "prerequisites"})
        tid = integer(row["id"], 0, 88)
        if tid in seen:
            raise ProtocolError("duplicate technology id")
        seen.add(tid)
        prereqs = row["prerequisites"]
        if not isinstance(prereqs, list) or len(prereqs) != 2:
            raise ProtocolError("expected two prerequisites")
        tech_tokens.extend([
            tid,
            boolean(row["improves_probe"]),
            integer(row["owners"], 0, 255),
            integer(prereqs[0], -2, 88),
            integer(prereqs[1], -2, 88),
        ])
    tokens = [
        "probe_morale_rates",
        actor,
        target,
        integer(data["unit_morale"], 0, 6),
        integer(data["actor_probe"], -16, 16),
        integer(data["target_probe"], -16, 16),
        choice(data["telepathic_matrix"], MATRIX_MAP),
        choice(data["target_base"], TARGET_BASE_MAP),
        boolean(data["algorithmic_enhancement"]),
        boolean(data["hunter_seeker"]),
        integer(data["risk"], -1, 10),
        *tech_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_atrocity(data):
    fields(data, {
        "actor", "victim", "actor_human", "event", "skip_initial_check",
        "skip_species_check", "repeals", "reinstatements", "sunspots",
        "difficulty", "actor_status", "victim_status", "victim_agenda",
        "atrocities", "major_atrocities", "blemishes", "gifts", "sanctions",
    })
    actor = integer(data["actor"], 1, 7)
    victim = integer(data["victim"], 1, 7)
    if actor == victim:
        raise ProtocolError("actor and victim must be distinct")
    tokens = [
        "two_party_atrocity",
        actor,
        victim,
        boolean(data["actor_human"]),
        choice(data["event"], ATROCITY_EVENT_MAP),
        boolean(data["skip_initial_check"]),
        boolean(data["skip_species_check"]),
        integer(data["repeals"], 0, 100),
        integer(data["reinstatements"], 0, 100),
        integer(data["sunspots"], 0, 100),
        integer(data["difficulty"], 0, 5),
        integer(data["actor_status"], 0, 0xFFFFFFFF),
        integer(data["victim_status"], 0, 0xFFFFFFFF),
        integer(data["victim_agenda"], 0, 0xFFFFFFFF),
        integer(data["atrocities"], 0, 1000),
        integer(data["major_atrocities"], 0, 1000),
        integer(data["blemishes"], 0, 1000),
        integer(data["gifts"], 0, 1000),
        integer(data["sanctions"], 0, 100000),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_design_weapon(data):
    fields(data, {"faction", "budget", "restrict_modes", "known_techs", "components"})
    comps = data["components"]
    if not isinstance(comps, list) or len(comps) > 26:
        raise ProtocolError("invalid weapon components list")
    seen = set()
    c_tokens = [len(comps)]
    for row in comps:
        fields(row, {"slot", "tech", "offense", "mode", "cost"})
        slot = integer(row["slot"], 0, 25)
        if slot in seen:
            raise ProtocolError("duplicate weapon slot")
        seen.add(slot)
        c_tokens.extend([
            slot,
            integer(row["tech"], -2, 88),
            integer(row["offense"], -128, 127),
            integer(row["mode"], 0, 255),
            integer(row["cost"], 0, 255),
        ])
    tokens = [
        "design_weapon",
        integer(data["faction"], 1, 7),
        integer(data["budget"], -255, 255),
        boolean(data["restrict_modes"]),
        *encode_known_techs(data["known_techs"]),
        *c_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_design_armor(data):
    fields(data, {"faction", "budget", "expansion", "known_techs", "components"})
    comps = data["components"]
    if not isinstance(comps, list) or len(comps) > 14:
        raise ProtocolError("invalid armor components list")
    seen = set()
    c_tokens = [len(comps)]
    for row in comps:
        fields(row, {"slot", "tech", "defense", "cost"})
        slot = integer(row["slot"], 0, 13)
        if slot in seen:
            raise ProtocolError("duplicate armor slot")
        seen.add(slot)
        c_tokens.extend([
            slot,
            integer(row["tech"], -2, 88),
            integer(row["defense"], -128, 127),
            integer(row["cost"], 0, 255),
        ])
    tokens = [
        "design_armor",
        integer(data["faction"], 1, 7),
        integer(data["budget"], 0, 255),
        boolean(data["expansion"]),
        *encode_known_techs(data["known_techs"]),
        *c_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_design_chassis(data):
    fields(data, {"faction", "triad", "speed_request", "known_techs", "components"})
    comps = data["components"]
    if not isinstance(comps, list) or len(comps) > 9:
        raise ProtocolError("invalid chassis components list")
    seen = set()
    c_tokens = [len(comps)]
    for row in comps:
        fields(row, {"slot", "tech", "triad", "speed", "range", "missile"})
        slot = integer(row["slot"], 0, 8)
        if slot in seen:
            raise ProtocolError("duplicate chassis slot")
        seen.add(slot)
        c_tokens.extend([
            slot,
            integer(row["tech"], -2, 88),
            integer(row["triad"], 0, 2),
            integer(row["speed"], 0, 255),
            integer(row["range"], 0, 255),
            boolean(row["missile"]),
        ])
    tokens = [
        "design_chassis",
        integer(data["faction"], 1, 7),
        integer(data["triad"], -1, 2),
        integer(data["speed_request"], -128, 255),
        *encode_known_techs(data["known_techs"]),
        *c_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_design_reactor(data):
    fields(data, {"faction", "known_techs", "components"})
    comps = data["components"]
    if not isinstance(comps, list) or len(comps) > 4:
        raise ProtocolError("invalid reactor components list")
    seen = set()
    c_tokens = [len(comps)]
    for row in comps:
        fields(row, {"slot", "tech"})
        slot = integer(row["slot"], 0, 3)
        if slot in seen:
            raise ProtocolError("duplicate reactor slot")
        seen.add(slot)
        c_tokens.extend([slot, integer(row["tech"], -2, 88)])
    tokens = [
        "design_reactor",
        integer(data["faction"], 1, 7),
        *encode_known_techs(data["known_techs"]),
        *c_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_score_and_rankings(data):
    if not isinstance(data, dict) or not isinstance(data.get("operation"), str):
        raise ProtocolError("score_and_rankings requires string operation")
    op = data["operation"]
    if op == "score":
        fields(data, {
            "operation", "faction", "faction_difficulty", "home_pop", "rival_pop",
            "commerce", "sanctions", "owned_prefix", "thoughts", "projects",
            "ascent", "credits", "marked", "objective", "objective_weight",
            "threshold", "relations", "cooperative", "conquest", "ironman",
            "scenario", "cheated", "turn", "player_flags", "native_life",
        })
        tokens = [
            "faction_score",
            integer(data["faction"], 1, 7),
            integer(data["faction_difficulty"], 0, 5),
            integer(data["home_pop"], 0, 10000),
            integer(data["rival_pop"], 0, 10000),
            integer(data["commerce"], 0, 100000),
            boolean(data["sanctions"]),
            integer(data["owned_prefix"], 0, 89),
            integer(data["thoughts"], 0, 10000),
            integer(data["projects"], 0, 32),
            choice(data["ascent"], ASCENT_MAP),
            integer(data["credits"], 0, 1_000_000),
            boolean(data["marked"]),
            choice(data["objective"], OBJECTIVE_MAP),
            integer(data["objective_weight"], 0, 1000),
            integer(data["threshold"], 0, 100000),
            choice(data["relations"], SCORE_REL_MAP),
            boolean(data["cooperative"]),
            boolean(data["conquest"]),
            boolean(data["ironman"]),
            boolean(data["scenario"]),
            boolean(data["cheated"]),
            integer(data["turn"], 0, 100000),
            integer(data["player_flags"], 0, 0xFFFFFFFF),
            integer(data["native_life"], 0, 2),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    if op == "rankings":
        fields(data, {
            "operation", "alive", "human", "tech_owners", "objective_only",
            "sort", "offense", "turn", "population", "unit_counts",
        })
        pop = data["population"]
        units = data["unit_counts"]
        if not isinstance(pop, list) or len(pop) != 7:
            raise ProtocolError("population must be 7 integers")
        if not isinstance(units, list) or len(units) != 7:
            raise ProtocolError("unit_counts must be 7 integers")
        tokens = [
            "faction_rankings",
            integer(data["alive"], 0, 255),
            integer(data["human"], 0, 255),
            integer(data["tech_owners"], 0, 255),
            boolean(data["objective_only"]),
            boolean(data["sort"]),
            integer(data["offense"], -128, 127),
            integer(data["turn"], 0, 100000),
            *(integer(p, 0, 100000) for p in pop),
            *(integer(u, 0, 100000) for u in units),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    raise ProtocolError(f"unsupported score_and_rankings operation: {op}")


def encode_zoc(data):
    fields(data, {
        "at", "altitude", "base_owner", "flat", "multiplayer",
        "observer", "relations", "occupants",
    })
    at = data["at"]
    if not isinstance(at, list) or len(at) != 2:
        raise ProtocolError("at must be [x, y]")
    qx = integer(at[0], 0, 11)
    qy = integer(at[1], 0, 7)
    if qx % 2 != qy % 2:
        raise ProtocolError("at coordinates must have equal parity")

    base_owner = -1 if data["base_owner"] is None else integer(data["base_owner"], 0, 7)
    rels = data["relations"]
    if not isinstance(rels, list) or len(rels) != 8:
        raise ProtocolError("relations must have 8 entries")
    rel_tokens = [choice(r, ZOC_REL_MAP) for r in rels]

    occs = data["occupants"]
    if not isinstance(occs, list) or len(occs) > 16:
        raise ProtocolError("invalid occupants list")
    seen_coords = set()
    occ_tokens = [len(occs)]
    for occ in occs:
        fields(occ, {"at", "altitude", "owner", "base", "stack"})
        oat = occ["at"]
        if not isinstance(oat, list) or len(oat) != 2:
            raise ProtocolError("occupant at must be [x, y]")
        ox = integer(oat[0], 0, 11)
        oy = integer(oat[1], 0, 7)
        if ox % 2 != oy % 2:
            raise ProtocolError("occupant coordinates must have equal parity")
        if (ox, oy) in seen_coords:
            raise ProtocolError("duplicate occupant coordinate")
        seen_coords.add((ox, oy))
        stack = occ["stack"]
        if not isinstance(stack, list) or len(stack) > 16:
            raise ProtocolError("invalid vehicle stack")
        stack_tokens = [len(stack)]
        for veh in stack:
            fields(veh, {"invisible", "visible_to"})
            stack_tokens.extend([boolean(veh["invisible"]), integer(veh["visible_to"], 0, 255)])
        occ_tokens.extend([
            ox, oy,
            integer(occ["altitude"], 0, 7),
            integer(occ["owner"], 0, 7),
            boolean(occ["base"]),
            *stack_tokens,
        ])

    tokens = [
        "zone_of_control",
        qx, qy,
        integer(data["altitude"], 0, 7),
        base_owner,
        boolean(data["flat"]),
        boolean(data["multiplayer"]),
        integer(data["observer"], 0, 7),
        *rel_tokens,
        *occ_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


ENCODERS = {
    "probe.base_mind_control_price.v1": encode_mind_control_price,
    "diplomacy.council_votes_and_eligibility.v1": encode_council,
    "diplomacy.friction_mood_patience.v1": encode_friction,
    "probe.morale_and_mission_rates.v1": encode_probe_morale,
    "diplomacy.two_party_atrocity.v1": encode_atrocity,
    "ai.design_weapon_budget.v1": encode_design_weapon,
    "ai.design_armor_budget.v1": encode_design_armor,
    "ai.design_pick_chassis.v1": encode_design_chassis,
    "ai.design_best_reactor.v1": encode_design_reactor,
    "faction.score_and_rankings.v1": encode_score_and_rankings,
    "map.zone_of_control.v1": encode_zoc,
}


def encode_input(algorithm, data):
    if algorithm not in ENCODERS:
        raise ProtocolError(f"Unsupported algorithm: {algorithm}")
    return ENCODERS[algorithm](data)


def run_cases(cases, target):
    rows = "".join(encode_input(case["algorithm"], case["input"]) for case in cases)
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"diplomacy-ai-{target}-", dir=build) as temporary:
        executable = Path(temporary) / ("candidate_diplomacy_ai.cjs" if target == "wasm" else "candidate_diplomacy_ai")
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler,
            str(DIRECTORY / "candidate_diplomacy_ai.cpp"),
            f"-I{ROOT / 'src'}",
            "-std=c++23", "-O2", "-Wall", "-Wextra", "-Werror",
        ]
        if target == "wasm":
            command.extend(["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sALLOW_MEMORY_GROWTH=1"])
        command.extend(["-o", str(executable)])
        subprocess.run(command, check=True, stdout=sys.stderr, timeout=120)
        run_cmd = ["node", str(executable)] if target == "wasm" else [str(executable)]
        completed = subprocess.run(
            run_cmd, input=rows, capture_output=True, text=True, check=True, timeout=60,
        )
        if completed.stderr:
            sys.stderr.write(completed.stderr)
        lines = completed.stdout.splitlines()
        if len(lines) != len(cases):
            raise ProtocolError("Candidate executable returned unexpected line count")
        return [decode_json(line) for line in lines]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("native", "wasm"), default="native")
    args = parser.parse_args()
    cases = load_request()["cases"]
    supported = [case for case in cases if case["algorithm"] in ALGORITHM_SET]
    outputs = iter(run_cases(supported, args.target)) if supported else iter(())
    results = []
    for case in cases:
        if case["algorithm"] in ALGORITHM_SET:
            results.append({"id": case["id"], "status": "ok", "output": next(outputs)})
        else:
            results.append({
                "id": case["id"],
                "status": "unsupported",
                "reason": f"Unknown diplomacy/AI candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-diplomacy-ai",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/espionage/MindControlPricing.h",
            "src/game/backend/espionage/ProbeMorale.h",
            "src/game/backend/council/VoteRules.h",
            "src/game/backend/diplomacy/FrictionRules.h",
            "src/game/backend/diplomacy/AtrocityRules.h",
            "src/game/backend/ai/DesignSelector.h",
            "src/game/backend/ai/ScoreRules.h",
            "src/game/backend/map/ZoneOfControl.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": "Clean-room C++23 diplomacy, probe pricing/morale, Planetary Council, AI design selection, faction score/rankings, and zone-of-control rule modules",
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Diplomacy/AI candidate adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
