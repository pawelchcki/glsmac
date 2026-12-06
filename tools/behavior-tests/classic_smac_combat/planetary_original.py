"""Observe Classic planetary defense, blast, crater and victim dispatch."""

import struct

from classic_smac.combat import BASE_OWNER, BASE_STRIDE, FACTION_STRIDE
from classic_smac.runtime import run
from classic_smac_combat import crt, planetary_crater as crater
from classic_smac_combat.checkpoints import (
    DESIGNS, FRAME, SENTINEL, SP, STRIDE, VEHICLES, Checkpoints, map_data, table, word,
)
from classic_smac_deep import diplomacy_atrocity as diplomacy
from combat_tactical import planetary_original as shared
from original import ProbeError
from protocol import ProtocolError

ALGORITHM = shared.ALGORITHM
TERRESTRIAL = "combat.classic_planetary_atrocity.v1"
SHOOT = ("shoot", 0x515270, 0x515559)
BASE = BASE_OWNER - 4
PODS = 0x95D9B8 + 2 * FACTION_STRIDE
USED = 0x95D50C + 2 * FACTION_STRIDE
SHOOT_FUNCTIONS = (
    SHOOT, ("base_find_2", 0x4F9520, 0x4F95EA), diplomacy.PARSE_NUM,
    ("parse_string", 0x633910, 0x63398A), *crt.FUNCTIONS,
)
BLAST_FUNCTIONS = (
    ("planet_busting design and range", 0x515599, 0x5155D9),
    ("planet_busting search and victim selection", 0x51592C, 0x515A34),
    crater.BASE_AT, crater.VEH_AT, crater.STACK_FIX,
)
ATTRIBUTION = (
    ("planet_busting victim selection", 0x515A1A, 0x515A34),
    ("planet_busting atrocity dispatch", 0x515A95, 0x515AA0),
)
FUNCTIONS = {
    ALGORITHM: tuple(dict.fromkeys((*SHOOT_FUNCTIONS, *BLAST_FUNCTIONS, *crater.FUNCTIONS, *ATTRIBUTION))),
    TERRESTRIAL: (*ATTRIBUTION, *diplomacy.FUNCTIONS),
}
SIZE = shared.SIZE


def algorithm_for(v):
    if v["stage"] == "atrocity" and (v["base_owner"], v["unit_owner"]) != (-1, -1):
        return TERRESTRIAL
    return ALGORITHM


def validate(algorithm, v):
    shared.validate(v)
    if v["stage"] == "interception" and v["flechette"] != "absent":
        raise ProtocolError("Flechette Defense requires Alien Crossfire")
    if algorithm != algorithm_for(v):
        raise ProtocolError("unexpected algorithm for Classic planetary stage")


def base_row(x, y, owner):
    row = bytearray(BASE_STRIDE)
    struct.pack_into("<hh", row, 0, x, y)
    row[4] = owner
    row[19:24] = b"Echo\0"
    return row


def shoot(oracle, v):
    x, y = v["center"]
    bx, by = shared.placed((x, y), (8, 6))
    tiles = bytearray(44 * SIZE * SIZE // 2)
    offset = shared.tile_offset(bx, by)
    tiles[offset+2], tiles[offset+8] = 2, 1
    scratch = [(0x91871C, 4), (0x9C397C, 4), (0x9C39A4, 8), (0x9C39CC, 4), (0x9C39F4, 256)]
    data = [*map_data(SIZE, SIZE, tiles, v["wrap"]), *crt.fixture(v["seed"]),
            (PODS, word(v["pods"])), (USED, word(v["used"])), (0x959FD4, word(1)),
            (BASE, base_row(bx, by, 2)), (0x9430D4, word(7)), (0x949308, word(0)),
            (0x959FF0, word(0)), (0x9C43F8, bytes(8)), *((a, bytes(n)) for a, n in scratch)]
    mutable = [*crt.MUTABLE, (PODS, PODS+4), (USED, USED+4), *((a, a+n) for a, n in scratch)]
    cpu = Checkpoints(oracle, SHOOT_FUNCTIONS, data, mutable, arguments=(1, 2, x, y))
    crt.install(cpu)
    attempts = []
    cpu.watch[0x5152DC] = lambda: attempts.append(dict(source="orbital", remainder=cpu.reg("edx")))
    cpu.watch[0x515468] = lambda: attempts.append(dict(source="orbital_sacrifice"))
    cpu.until(SHOOT[1], [SENTINEL])
    if cpu.reg("esp") != SP + 4 or cpu.reg("eax") not in (0, 1):
        raise ProbeError("unexpected Classic shoot return")
    return dict(intercepted=bool(cpu.reg("eax")), attempts=attempts, pods_after=cpu.i32(PODS),
                used_after=cpu.i32(USED), rng_state=cpu.i32(crt.SEED) & 0xFFFFFFFF)


def stack_slots(pairs):
    return [(SP - FRAME + offset, value) for offset, value in pairs]


def blast(oracle, v):
    x, y = v["center"]
    tx, ty = shared.placed((x, y), v["offset"])
    vehicle = bytearray(STRIDE)
    struct.pack_into("<hh", vehicle, 0, tx, ty)
    vehicle[14] = v["owner"]
    struct.pack_into("<hh", vehicle, 48, -1, -1)
    design = bytearray(STRIDE)
    design[39] = v["reactor"]
    design[42] = 5 if v["plan"] == "buster" else 1
    tiles = bytearray(44 * SIZE * SIZE // 2)
    if v["occupant"] != "empty":
        off = shared.tile_offset(tx, ty)
        tiles[off+2], tiles[off+8] = v["owner"], 1 if v["occupant"] == "base" else 2
    data = [*map_data(SIZE, SIZE, tiles, v["wrap"]), (VEHICLES, vehicle), (DESIGNS, design),
            *(table(oracle.image, addr, 81*4) for addr in (0x690D14, 0x691198)),
            table(oracle.image, 0x69161C, 20), (0x959FD4, word(v["occupant"] == "base")),
            (0x959FD0, word(v["occupant"] == "vehicle")), (0x949308, word(0)),
            (BASE, base_row(tx, ty, v["owner"])), (crater.ACTIVE, word(1))]
    locals_ = stack_slots(((0x44, -1), (0x48, x), (0x4C, y), (0x14, -1)))
    cpu = Checkpoints(oracle, BLAST_FUNCTIONS, data, [(crater.ACTIVE, crater.ACTIVE+4)], locals_)
    cpu.until(0x515599, [0x5155D9], {"esi": 0, "edi": y, "ebp": x})
    radius, count = cpu.i32(SP+0x10), cpu.i32(SP+0x18)
    visited = []
    cpu.watch[0x515995] = lambda: visited.append(cpu.args(2))
    stop = cpu.until(0x51592C, [0x5159C3, 0x5159FF, 0x515A34], {"esp": SP-12, "ebx": 1})
    action = {0x5159C3: "base_kill", 0x5159FF: "stack_kill", 0x515A34: "sweep_complete"}[stop]
    return dict(radius=radius, search_positions=count, tiles_visited=visited, next_action=action,
                target_slot=cpu.args(1)[0] if stop != 0x515A34 else None,
                base_victim=cpu.i32(SP+0x44), unit_victim=cpu.i32(SP+0x14))


def atrocity(oracle, v):
    cpu = Checkpoints(oracle, ATTRIBUTION, [(crater.ACTIVE, word(1))],
                      [(crater.ACTIVE, crater.ACTIVE+4)],
                      stack_slots(((0x44, v["base_owner"]), (0x14, v["unit_owner"]))))
    cpu.until(0x515A1A, [0x515A34])
    cpu.until(0x515A95, [0x515A9B], {"esp": SP-24, "ebx": 1})
    actor, victim = cpu.args(2)
    out = dict(dispatched_arguments=[actor, victim])
    if victim >= 0:
        profile = dict(actor=actor, victim=victim, event="major", difficulty=v["difficulty"],
                       repeals=int(v["repealed"]), reinstatements=0, atrocities=0, major_atrocities=v["prior_major"],
                       blemishes=0, gifts=0, sanctions=0, actor_human=False, skip_initial_check=False,
                       actor_status=0, victim_status=0, victim_agenda=0, sunspots=0)
        after = diplomacy.observe(oracle, profile)
        if after.pop("checkpoint") != "return":
            raise ProbeError("major atrocity did not return")
        out["diplomacy_after"] = after
    return out


def probe(oracle, algorithm, v):
    return {"interception": shoot, "blast": blast, "atrocity": atrocity, "crater": crater.probe}[v["stage"]](oracle, v)


if __name__ == "__main__":
    raise SystemExit(run(probe, FUNCTIONS, validate))
