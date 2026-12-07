"""Measure acquisition, research and setup calls in the fingerprinted Alien Crossfire image."""

import struct

from base_lifecycle.capture_original import CRT_THREAD, FIXTURES, dialog_stack, stack_service
from base_lifecycle.runtime import BASE, FACTION_STRIDE, FRAME, run
from original import TECH_OWNERS, TECH_STRIDE, TECH_TABLE, _integer
from protocol import ProtocolError, _fields

ALGORITHM = "technology.acquisition_and_research.v1"
ACHIEVED = 0x5BB000
RESEARCH = 0x5BE940
PICK = 0x5BEB70
WEIGHT_READERS = (0x5BDDF0, 0x5BDD90, 0x5BDDC0, 0x5BDD70)
SETUP_GRANTS = 0x5B298F
AFTER_SETUP_GRANTS = 0x5B2A15
SKIPPED_SETUP_GRANTS = 0x5B2AE8
DEFINITION_STRIDE = 0x59C
DATALINKS = 0x9A6540
TECH_SHARE = 0x946F50
FACTION_TRAITS = 0x946F58
TECH_SOURCE = 0x96CD4C
FLAGS = 0x96C9E0
LABS = 0x96CDA8
TARGET = 0x96CDAC
COST = 0x96CDB0
RANKING = 0x96CD3C
ACHIEVED_COUNT = 0x96EA30
GAME_RNG = 0x9BB568
CRT_RNG = CRT_THREAD + 0x14
PICK_IDS = (10, 20, 30, 40)
SECRETS = 48
BONUS_CANDIDATE = 31
SEED = 101

BOUNDS = {
    "grant": {"tech": (0, 88), "owners": (0, 255), "flags": (0, 511),
              "source": (-2, 7), "project_owner": (0, 7), "share_owner": (1, 7),
              "share_threshold": (0, 7), "turn": (0, 250)},
    "research": {"starting_labs": (0, 200), "cost": (1, 200),
                 "credit": (-5, 400), "owners": (0, 255)},
    "pick": {"priorities": (0, 15), "known": (0, 15), "seed": (0, 0xffffffff),
             "rotation": (0, 3)},
    "setup": {"turn": (0, 250), "initial_owners": (0, 255)}
}
BOOLS = {"grant": ("researching",), "research": ("secrets", "defer"),
         "pick": ("human",), "setup": ("expansion", "alien", "configured_bonus")}


def validate_case(case):
    data = case["input"]
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unknown acquisition contract")
    mode = data.get("operation")
    if not isinstance(mode, str) or mode not in BOUNDS:
        raise ProtocolError("unknown technology operation")
    _fields(data, {"operation", "faction", *BOUNDS[mode], *BOOLS[mode]})
    _integer(data["faction"], 1, 7, "faction")
    for field, bounds in BOUNDS[mode].items():
        _integer(data[field], *bounds, field)
    for field in BOOLS[mode]:
        if type(data[field]) is not bool:
            raise ProtocolError(f"{field} must be a boolean")
    return data


def word(rt, address):
    return int.from_bytes(rt.read(address, 4), "little")


def initialize(rt):
    # The game constructs original dialog objects on the stack, including during AI calls.
    dialog_stack(rt)
    stack_service(rt, 0x6491C3, 0, False, CRT_THREAD)  # CRT per-thread storage
    stack_service(rt, 0x5FD370, 0, False, 0)  # presentation timer
    stack_service(rt, 0x5BF310, 2, False, 0)  # first-discovery message, return value unused
    for address, value in (
        (0x9B90F8, FIXTURES + 0x4000), (0x9B90DC, FIXTURES + 0x3000), (0x9B90E4, 0x100),
        (0x7F685C, FIXTURES + 0x80),  # empty graphics list
        (0x939284, 0), (0x9A64E8, 0), (0x9A64D4, 20), (0x9A6488, 1),
        (0x9A64CC, 0), (0x689370, -1), (0x93F660, 0), (0x945F48, 0),
        (0x9A649C, 0), (0x949758, 100), (0x949888, 56), (0x9A64C4, 3),
        (GAME_RNG, SEED), (CRT_RNG, SEED),
    ):
        rt.write_int(address, value)
    rt.write(0x9A6514, b"\xff" * 256)  # all projects unbuilt
    rt.write(TECH_OWNERS, bytes(89))
    # Only explicitly configured rows participate in selection.
    row = bytes(36) + struct.pack("<ii", -2, -2)
    rt.write(TECH_TABLE, row * 89)
    for faction in range(1, 8):
        offset = faction * FACTION_STRIDE
        rt.write_int(TARGET + offset, -1)
        rt.write_int(COST + offset, -1)
        rt.write_int(0x946F48 + faction * DEFINITION_STRIDE, 100)
    rt.write(0x9AB8CE, struct.pack("<h", -2))  # no priority override for the colony pod


def enable(rt, tech, prerequisites=(-1, -1)):
    rt.write(TECH_TABLE + tech * TECH_STRIDE + 36, struct.pack("<ii", *prerequisites))


def owner(rt, tech):
    return rt.read(TECH_OWNERS + tech, 1)[0]


def grant(rt, data):
    tech, faction = data["tech"], data["faction"]
    enable(rt, tech)
    rt.write_int(TECH_TABLE + tech * TECH_STRIDE, data["flags"])
    rt.write(TECH_OWNERS + tech, bytes([data["owners"]]))
    rt.write_int(0x9A64D4, data["turn"])
    if data["project_owner"]:
        rt.write_int(DATALINKS, 0)
        rt.write_int(0x9A64CC, 1)
        rt.write(BASE + 4, bytes([data["project_owner"]]))
    rt.write_int(TECH_SHARE + data["share_owner"] * DEFINITION_STRIDE, data["share_threshold"])
    for slot in range(1, 8):
        offset = slot * FACTION_STRIDE
        rt.write_int(TARGET + offset, tech if data["researching"] else (tech + 1) % 89)
        rt.write(TECH_SOURCE + offset + tech, b"\xff")
    rt.cdecl(ACHIEVED, faction, tech, data["source"], 0, instruction_limit=1_000_000)
    slots = [slot * FACTION_STRIDE for slot in range(1, 8)]
    return {
        "owner_mask": owner(rt, tech),
        "sources": [rt.read(TECH_SOURCE + off + tech, 1)[0] for off in slots],
        "targets": [rt.read_int(TARGET + off) for off in slots],
        "achieved_counts": [rt.read_int(ACHIEVED_COUNT + off) for off in slots],
        "rankings": [rt.read_int(RANKING + off) for off in slots],
        "player_flags": [word(rt, FLAGS + off) for off in slots],
        "transcendent_counts": [rt.read_int(0x96CD48 + off) for off in slots],
        "commerce": [rt.read_int(0x96CCE4 + off) for off in slots],
        "fungus": [list(struct.unpack("<3i", rt.read(0x96CCF4 + off, 12))) for off in slots],
    }


def research(rt, data):
    faction = data["faction"]
    offset = faction * FACTION_STRIDE
    enable(rt, SECRETS)
    enable(rt, BONUS_CANDIDATE, (SECRETS, -1))
    rt.write_int(TECH_TABLE + SECRETS * TECH_STRIDE, int(data["secrets"]))
    rt.write(TECH_OWNERS + SECRETS, bytes([data["owners"]]))
    rt.write_int(TARGET + offset, SECRETS)
    rt.write_int(LABS + offset, data["starting_labs"])
    rt.write_int(COST + offset, data["cost"])
    # Suppress the final new-target prompt. The free-tech selection inside advance still runs.
    rt.write_int(0x945F48, 1)
    rt.write_int(0x93F660, int(data["defer"]))
    rt.cdecl(RESEARCH, faction, data["credit"], instruction_limit=1_000_000)
    return {
        "owner_masks": [owner(rt, SECRETS), owner(rt, BONUS_CANDIDATE)],
        "labs": rt.read_int(LABS + offset), "cost": rt.read_int(COST + offset),
        "target": rt.read_int(TARGET + offset), "achieved_count": rt.read_int(ACHIEVED_COUNT + offset),
        "saved_advances": rt.read_int(0x96CDB4 + offset), "player_flags": word(rt, FLAGS + offset),
    }


def pick(rt, data):
    faction = data["faction"]
    offset = faction * FACTION_STRIDE
    enable(rt, 1)
    rt.write(TECH_OWNERS + 1, bytes([1 << faction]))
    rt.write_int(0x9A649C, 0x200)  # blind research
    rt.write_int(0x9A64E8, (1 << faction) if data["human"] else 0)
    for index in range(4):
        rt.write_int(0x96CDC0 + offset + 4 * index, (data["priorities"] >> index) & 1)
    for address in (GAME_RNG, CRT_RNG):
        rt.write(address, struct.pack("<I", data["seed"]))
    for index, tech in enumerate(PICK_IDS):
        enable(rt, tech, (1, -1))
        weights = [1] * 4
        weights[(index + data["rotation"]) % 4] = 8
        rt.write(TECH_TABLE + tech * TECH_STRIDE + 20, struct.pack("<4i", *weights))
        if data["known"] & (1 << index):
            rt.write(TECH_OWNERS + tech, bytes([1 << faction]))
    weights = [[rt.cdecl(address, tech) for address in WEIGHT_READERS] for tech in PICK_IDS]
    choice = rt.cdecl(PICK, faction, 0, -1, 0, instruction_limit=1_000_000)
    return {"selected": struct.unpack("<i", struct.pack("<I", choice))[0],
            "weights": weights, "game_rng": word(rt, GAME_RNG), "crt_rng": word(rt, CRT_RNG)}


def setup(rt, data):
    faction = data["faction"]
    definition = faction * DEFINITION_STRIDE
    rt.write_int(0x9A6488, int(data["expansion"]))
    rt.write_int(0x9A64D4, data["turn"])
    rt.write_int(FACTION_TRAITS + definition, 0x80 if data["alien"] else 0)
    rt.write_int(0x946F5C + definition, int(data["configured_bonus"]))
    rt.write_int(0x946F60 + definition, 0)  # technology bonus
    rt.write_int(0x946F80 + definition, 7)
    for tech in (7, 78, 79):
        enable(rt, tech)
        rt.write(TECH_OWNERS + tech, bytes([data["initial_owners"]]))
    rt.write_int(FRAME - 12, definition)
    rt.write_int(FRAME + 12, 0)  # ordinary setup
    stop = rt.segment(SETUP_GRANTS, (AFTER_SETUP_GRANTS, SKIPPED_SETUP_GRANTS),
                      registers={"EBX": faction}, instruction_limit=1_000_000)
    return {"reached_grant_block_end": stop == AFTER_SETUP_GRANTS,
            "owner_masks": [owner(rt, tech) for tech in (7, 78, 79)],
            "achieved_count": rt.read_int(ACHIEVED_COUNT + faction * FACTION_STRIDE)}


def observe(rt, data):
    return {"grant": grant, "research": research, "pick": pick, "setup": setup}[data["operation"]](rt, data)


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize))
