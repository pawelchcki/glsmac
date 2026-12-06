"""Observe the original Planet Buster interception, footprint and atrocity dispatch."""

from pathlib import Path
import struct

from combat_tactical import crater, crt
from combat_tactical.checkpoints import (
    DESIGNS, FRAME, SENTINEL, SP, STRIDE, VEHICLES, Checkpoints, map_data, table, word,
)
from diplomacy_probe import atrocity_original as diplomacy
from economy.reference_runner import run_contract
from original import FACTION_STRIDE, ProbeError, _integer
from protocol import ProtocolError, _fields

ROOT = Path(__file__).resolve().parents[1]
ALGORITHM = "combat.tactical_planetary.v1"
SHOOT = ("shoot", 0x500560, 0x500B51)
BASE = 0x97D040
PODS = 0x96D1F4 + 2*FACTION_STRIDE
USED = 0x96CD44 + 2*FACTION_STRIDE
FUNCTIONS = (
    SHOOT, ("base_at", 0x4E3A50, 0x4E3B7F), ("base_find_2", 0x4E3C60, 0x4E3D4B),
    ("absolute distance", 0x644F3A, 0x644F45), ("facility bitfield", 0x50BA00, 0x50BA27),
    *diplomacy.PARSERS, *crt.FUNCTIONS,
    ("planet_busting, reactor and search size", 0x500B9A, 0x500BD9),
    ("planet_busting, blast sweep and victim selection", 0x500F3B, 0x501050),
    ("planet_busting, atrocity dispatch", 0x5010A7, 0x5010B1),
    ("veh_at", 0x5BFE90, 0x5BFF9E), ("stack_fix", 0x5B8E10, 0x5B8E36),
    diplomacy.MAJOR, diplomacy.REPUTATION, *crater.FUNCTIONS,
)
SIZE = 16
FACILITIES = {"absent": None, "target": (0, 0), "neighbor": (1, 1),
              "edge": (4, 0), "beyond": (6, 0), "other_side": (-2, 0)}
CENTERS = ((0, 0), (1, 1), (8, 8), (14, 14), (15, 15))
OFFSETS = ((0, 0), (1, 1), (2, 0), (3, 1), (4, 0), (6, 0), (7, 1), (8, 0), (-1, -1), (-2, 2))


def enum(value, names):
    if type(value) is not str or value not in names:
        raise ProtocolError(f"expected a value in {tuple(names)}")


def point(p, choices):
    if type(p) is not list or any(type(i) is not int for i in p) or tuple(p) not in choices:
        raise ProtocolError("unsupported map coordinate or displacement")


def validate(v):
    stage = v.get("stage")
    if stage == "crater":
        return crater.validate(v)
    if stage == "interception":
        _fields(v, {"stage", "pods", "used", "seed", "flechette", "owner", "wrap", "center"})
        _integer(v["pods"], 0, 8, "pods")
        _integer(v["used"], 0, v["pods"], "used")
        _integer(v["seed"], 0, 2**32-1, "seed")
        enum(v["flechette"], FACILITIES)
        _integer(v["owner"], 1, 3, "facility owner")
    elif stage == "blast":
        _fields(v, {"stage", "reactor", "plan", "occupant", "owner", "offset", "center", "wrap"})
        _integer(v["reactor"], 1, 4, "reactor")
        _integer(v["owner"], 1, 3, "owner")
        enum(v["plan"], ("buster", "conventional"))
        enum(v["occupant"], ("empty", "base", "vehicle"))
        point(v["offset"], OFFSETS)
    elif stage == "atrocity":
        _fields(v, {"stage", "base_owner", "unit_owner", "prior_major", "repealed", "difficulty"})
        _integer(v["prior_major"], 0, 8, "prior major atrocities")
        _integer(v["difficulty"], 0, 5, "difficulty")
        for key in ("base_owner", "unit_owner"):
            if type(v[key]) is not int or v[key] not in (-1, 2, 3):
                raise ProtocolError("unsupported recorded victim slot")
        if type(v["repealed"]) is not bool:
            raise ProtocolError("expected boolean repeal")
        return
    else:
        raise ProtocolError("unknown planetary stage")
    point(v["center"], CENTERS)
    if type(v["wrap"]) is not bool:
        raise ProtocolError("expected boolean wrap")


def native_tables(oracle):
    return [table(oracle.image, addr, 81*4) for addr in (0x66EFBC, 0x66F440)]


def tile_offset(x, y):
    return 44*(SIZE//2*y + x//2)


def placed(center, delta):
    # Object coordinates are fixed even for non-wrapping maps. A wrapped object
    # at the opposite edge is useful for detecting flat-map search differences.
    return tuple((coord+step) % SIZE for coord, step in zip(center, delta, strict=True))


def base_row(x, y, owner, flechette):
    row = bytearray(308)
    struct.pack_into("<hh", row, 0, x, y)
    row[4] = owner
    row[19:24] = b"Echo\0"
    if flechette:
        row[140 + 39//8] |= 1 << (39 % 8)
    return row


def shoot(oracle, v):
    x, y = v["center"]
    tiles = bytearray(44*SIZE*SIZE//2)
    rows = []
    pos = FACILITIES[v["flechette"]]
    if pos is not None:
        fx, fy = placed((x, y), pos)
        rows.append(base_row(fx, fy, v["owner"], True))
    # A distant defender-owned base supplies the report name for every outcome.
    rows.append(base_row(*placed((x, y), (8, 6)), 2, False))
    for row in rows:
        bx, by = struct.unpack_from("<hh", row)
        off = tile_offset(bx, by)
        tiles[off+2], tiles[off+8] = row[4], 1
    scratch = [(0x90EA04, 4), (0x9BB570, 4), (0x9BB598, 8), (0x9BB5C0, 4), (0x9BB5E8, 256)]
    data = [*map_data(SIZE, SIZE, tiles, v["wrap"]), *native_tables(oracle), *crt.fixture(v["seed"]),
            (PODS, word(v["pods"])), (USED, word(v["used"])), (0x9A64CC, word(len(rows))),
            (BASE, b"".join(rows)), (0x939284, word(7)), (0x93F660, word(0)), (0x9A64E8, word(0)),
            (0x9BBFEC, bytes(8)), *((a, bytes(n)) for a,n in scratch)]
    mutable = [*crt.MUTABLE, (PODS, PODS+4), (USED, USED+4), *((a,a+n) for a,n in scratch)]
    cpu = Checkpoints(oracle, FUNCTIONS, data, mutable, arguments=(1, 2, x, y))
    crt.install(cpu)
    attempts = []
    def log(source):
        attempts.append(dict(source=source, remainder=cpu.reg("edx")))
    cpu.watch[0x500695] = lambda: log("orbital")
    cpu.watch[0x5007A1] = lambda: log("flechette")
    cpu.watch[0x500A48] = lambda: attempts.append(dict(source="orbital_sacrifice"))
    cpu.until(SHOOT[1], [SENTINEL])
    if cpu.reg("esp") != SP+4 or cpu.reg("eax") not in (0, 1):
        raise ProbeError("unexpected shoot return")
    return dict(intercepted=bool(cpu.reg("eax")), attempts=attempts, pods_after=cpu.i32(PODS),
                used_after=cpu.i32(USED), rng_state=cpu.i32(crt.SEED) & 0xFFFFFFFF)


def blast(oracle, v):
    x, y = v["center"]
    tx, ty = placed((x, y), v["offset"])
    actor = 1
    vehicle = bytearray(STRIDE)
    struct.pack_into("<hh", vehicle, 0, tx, ty)
    struct.pack_into("<h", vehicle, 10, 0)
    vehicle[14] = v["owner"]
    struct.pack_into("<hh", vehicle, 48, -1, -1)
    design = bytearray(STRIDE)
    design[39] = v["reactor"]
    design[42] = 5 if v["plan"] == "buster" else 1
    tiles = bytearray(44*SIZE*SIZE//2)
    if v["occupant"] != "empty":
        off = tile_offset(tx, ty)
        tiles[off+2], tiles[off+8] = v["owner"], 1 if v["occupant"] == "base" else 2
    data = [*map_data(SIZE, SIZE, tiles, v["wrap"]), *native_tables(oracle), (VEHICLES, vehicle),
            (DESIGNS, design), table(oracle.image, 0x66F8C4, 20), (0x9A64CC, word(v["occupant"] == "base")),
            (0x9A64C8, word(v["occupant"] == "vehicle")), (0x93F660, word(0)),
            (BASE, base_row(tx, ty, v["owner"], False)), (0x91561C, word(1))]
    local = [(8, -1), (12, x), (16, y), (-0x10, -1)]
    cpu = Checkpoints(oracle, FUNCTIONS, data, [(0x91561C,0x915620)], local)
    # The launch and scan frames share the original's observed range. Slot zero
    # supplies the launch design in the first segment and the occupant in the second.
    cpu.until(0x500B9A, [0x500BD9], {"esi": 0, "edi": y})
    radius, count = cpu.frame(-8), cpu.frame(-0x14)
    visited = []
    cpu.watch[0x500FA8] = lambda: visited.append(cpu.args(2))
    stop = cpu.until(0x500F3B, [0x500FD7, 0x501011, 0x50104E],
                     {"esp": SP, "ebx": actor, "esi": x, "edi": y})
    action = {0x500FD7:"base_kill", 0x501011:"stack_kill", 0x50104E:"sweep_complete"}[stop]
    return dict(radius=radius, search_positions=count, tiles_visited=visited, next_action=action,
                target_slot=cpu.args(1)[0] if stop != 0x50104E else None,
                base_victim=cpu.frame(8), unit_victim=cpu.frame(-0x10))


def atrocity(oracle, v):
    cpu = Checkpoints(oracle, FUNCTIONS, [(0x91561C, word(1))], [(0x91561C,0x915620)],
                      [(8, v["base_owner"]), (-0x10, v["unit_owner"])])
    cpu.until(0x501037, [0x50104E])
    cpu.until(0x5010A7, [0x5010AC], {"ebx": 1})
    actor, victim = cpu.args(2)
    out = dict(dispatched_arguments=[actor, victim])
    if victim >= 0:
        # Use the actual dispatched pair for the separate bounded two-party
        # diplomacy fixture. Its existing contract specifies all other globals.
        profile = dict(actor=actor, victim=victim, event="major", difficulty=v["difficulty"],
                       repeals=int(v["repealed"]), reinstatements=0, atrocities=0, major_atrocities=v["prior_major"],
                       blemishes=0, gifts=0, sanctions=0, actor_human=False, skip_initial_check=False,
                       skip_species_check=False, actor_status=0, victim_status=0, victim_agenda=0, sunspots=0)
        out["diplomacy_after"] = diplomacy.observe(oracle, profile)
    return out


STAGES = {"crater": crater.probe, "interception": shoot, "blast": blast, "atrocity": atrocity}


def probe(oracle, values):
    return STAGES[values["stage"]](oracle, values)


if __name__ == "__main__":
    raise SystemExit(run_contract(__file__, ALGORITHM, validate, probe, FUNCTIONS, [
        ROOT/"combat_tactical/checkpoints.py", ROOT/"economy/blocks.py", Path(crt.__file__), Path(diplomacy.__file__), Path(crater.__file__)]))
