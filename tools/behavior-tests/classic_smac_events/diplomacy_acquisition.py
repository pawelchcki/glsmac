"""Classic SMAC acquisition fixture and observation boundaries."""

import struct

from base_lifecycle.capture_original import CRT_THREAD, FIXTURES, dialog_stack, stack_service
from base_lifecycle.runtime import FRAME
from classic_smac.tiles import BASE_TABLE as BASE, FACTION_STRIDE
from classic_smac.core import TECH_OWNERS, TECH_STRIDE, TECH_TABLE

ALGORITHM = "technology.acquisition_and_research.v1"
ACHIEVED = 0x5D2480
RESEARCH = 0x5D5E60
PICK = 0x5D6080
WEIGHT_READERS = (0x5D52B0, 0x5D5270, 0x5D5290, 0x5D5250)
SETUP_GRANTS = 0x5C9DC0
AFTER_SETUP_GRANTS = 0x5C9E10
SKIPPED_SETUP_GRANTS = 0x5C9EDC
DEFINITION_STRIDE = 0x59C
DATALINKS = 0x95A048
TECH_SHARE = 0x95A9C8
TECH_SOURCE = 0x95D514
FLAGS = 0x95D1A8
LABS = 0x95D570
TARGET = 0x95D574
COST = 0x95D578
RANKING = 0x95D504
ACHIEVED_COUNT = 0x95F1F4
GAME_RNG = 0x9C3974
CRT_RNG = CRT_THREAD + 0x14
PICK_IDS = (10, 20, 30, 40)
SECRETS = 48
BONUS_CANDIDATE = 31
SEED = 101

def word(rt, address):
    return int.from_bytes(rt.read(address, 4), "little")


def initialize(rt):
    # The game constructs original dialog objects on the stack, including during AI calls.
    dialog_stack(rt)
    stack_service(rt, 0x665681, 0, False, CRT_THREAD)  # CRT per-thread storage
    stack_service(rt, 0x616490, 0, False, 0)  # presentation timer
    stack_service(rt, 0x5D6330, 2, False, 0)  # first-discovery message, return value unused
    for address, value in (
        (0x9C15B8, FIXTURES + 0x4000), (0x9C159C, FIXTURES + 0x3000), (0x9C15A4, 0x100),
        (0x813774, FIXTURES + 0x80),  # empty graphics list
        (0x9430D4, 0), (0x959FF0, 0), (0x959FDC, 20),
        (0x959FD4, 0), (0x6AAE18, -1), (0x949308, 0), (0x94FB74, 0),
        (0x959FA4, 0), (0x9BA448, 100), (0x9B8B10, 56), (0x959FCC, 3),
        (GAME_RNG, SEED), (CRT_RNG, SEED),
    ):
        rt.write_int(address, value)
    rt.write(0x95A01C, b"\xff" * (33 * 4))  # all projects unbuilt
    rt.write(TECH_OWNERS, bytes(89))
    # Only explicitly configured rows participate in selection.
    row = bytes(36) + struct.pack("<ii", -2, -2)
    rt.write(TECH_TABLE, row * 89)
    for faction in range(1, 8):
        offset = faction * FACTION_STRIDE
        rt.write_int(TARGET + offset, -1)
        rt.write_int(COST + offset, -1)
        rt.write_int(0x95A9C0 + faction * DEFINITION_STRIDE, 100)
    rt.write(0x9B024E, struct.pack("<h", -2))  # no priority override for the colony pod


def enable(rt, tech, prerequisites=(-1, -1)):
    rt.write(TECH_TABLE + tech * TECH_STRIDE + 36, struct.pack("<ii", *prerequisites))


def owner(rt, tech):
    return rt.read(TECH_OWNERS + tech, 1)[0]


def grant(rt, data):
    tech, faction = data["tech"], data["faction"]
    enable(rt, tech)
    rt.write_int(TECH_TABLE + tech * TECH_STRIDE, data["flags"])
    rt.write(TECH_OWNERS + tech, bytes([data["owners"]]))
    rt.write_int(0x959FDC, data["turn"])
    if data["project_owner"]:
        rt.write_int(DATALINKS, 0)
        rt.write_int(0x959FD4, 1)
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
        "transcendent_counts": [rt.read_int(0x95D510 + off) for off in slots],
        "commerce": [rt.read_int(0x95D4AC + off) for off in slots],
        "fungus": [list(struct.unpack("<3i", rt.read(0x95D4BC + off, 12))) for off in slots],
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
    rt.write_int(0x94FB74, 1)
    rt.write_int(0x949308, int(data["defer"]))
    rt.cdecl(RESEARCH, faction, data["credit"], instruction_limit=1_000_000)
    return {
        "owner_masks": [owner(rt, SECRETS), owner(rt, BONUS_CANDIDATE)],
        "labs": rt.read_int(LABS + offset), "cost": rt.read_int(COST + offset),
        "target": rt.read_int(TARGET + offset), "achieved_count": rt.read_int(ACHIEVED_COUNT + offset),
        "saved_advances": rt.read_int(0x95D57C + offset), "player_flags": word(rt, FLAGS + offset),
    }


def pick(rt, data):
    faction = data["faction"]
    offset = faction * FACTION_STRIDE
    enable(rt, 1)
    rt.write(TECH_OWNERS + 1, bytes([1 << faction]))
    rt.write_int(0x959FA4, 0x200)  # blind research
    rt.write_int(0x959FF0, (1 << faction) if data["human"] else 0)
    for index in range(4):
        rt.write_int(0x95D588 + offset + 4 * index, (data["priorities"] >> index) & 1)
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

    rt.write_int(0x959FDC, data["turn"])
    rt.write_int(0x95A9D4 + definition, int(data["configured_bonus"]))
    rt.write_int(0x95A9D8 + definition, 0)  # technology bonus
    rt.write_int(0x95A9F8 + definition, 7)
    for tech in (7, 78, 79):
        enable(rt, tech)
        rt.write(TECH_OWNERS + tech, bytes([data["initial_owners"]]))
    rt.write_int(FRAME - 256 + 0x38, definition)
    stop = rt.segment(SETUP_GRANTS, (AFTER_SETUP_GRANTS, SKIPPED_SETUP_GRANTS),
                      registers={"EBP": faction}, instruction_limit=1_000_000)
    return {"reached_grant_block_end": stop == AFTER_SETUP_GRANTS,
            "owner_masks": [owner(rt, tech) for tech in (7, 78, 79)],
            "achieved_count": rt.read_int(ACHIEVED_COUNT + faction * FACTION_STRIDE)}


def observe(rt, data):
    return {"grant": grant, "research": research, "pick": pick, "setup": setup}[data["operation"]](rt, data)
