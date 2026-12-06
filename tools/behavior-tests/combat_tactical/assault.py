"""Observe two order_veh amphibious gates and their original message dispatch."""

from itertools import product
import struct

from combat_tactical.checkpoints import DESIGNS, SP, STRIDE, VEHICLES, Checkpoints, map_data, word
from original import FACTION_STRIDE, IMAGE_BASE, ProbeError, _integer
from protocol import ProtocolError, _fields

FUNCTIONS = (
    ("order_veh, target base and map water flags", 0x5948F0, 0x59499E),
    ("order_veh, actor triad", 0x5949D8, 0x594A0B),
    ("order_veh, sea destination", 0x595083, 0x5950F4),
    ("order_veh, hostile sea base entry", 0x5952A4, 0x5952C6),
    ("order_veh, source water assault", 0x59573A, 0x5957DE),
    ("order_veh, sea base restriction message", 0x59676F, 0x5967CF),
    ("order_veh, landing restriction message", 0x596EC0, 0x596F75),
    ("base_at", 0x4E3A50, 0x4E3B7F), ("has_abil", 0x5BF1F0, 0x5BF310),
    ("abil_index", 0x581170, 0x581187), ("parse_say", 0x625E50, 0x625EB3),
    ("label lookup", 0x6169A0, 0x6169BB), ("string append", 0x645470, 0x645550),
    ("sea-destination continuation", 0x59533D, 0x595340),
    ("end order continuation", 0x599B1A, 0x599B1D),
)
PROMPTS = {0x5967C5, 0x596F4E, 0x596F6B}
SEA_CONTINUE = 0x59533D
SOURCE_CONTINUE = 0x5957D7
END_ORDER = 0x599B1A
POOL = 0x03005000
SUBSTITUTION = 0x009BB5E8


def validate(v):
    _fields(v, {"stage", "gate", "origin_altitude", "target_altitude", "source_base",
                "target_base", "plan", "pods", "feedback"})
    if v["stage"] != "amphibious" or v["gate"] not in ("destination", "origin"):
        raise ProtocolError("unknown amphibious gate")
    for field in ("origin_altitude", "target_altitude"):
        _integer(v[field], 0, 7, field)
    for field in ("pods", "source_base", "target_base"):
        if type(v[field]) is not bool:
            raise ProtocolError(f"{field} must be boolean")
    if v["plan"] not in ("combat", "probe") or v["feedback"] not in ("local", "remote", "quiet"):
        raise ProtocolError("unknown amphibious plan or feedback context")


def rows():
    for target, base, pods, feedback in product((0, 2, 3, 7), (False, True), (False, True),
                                               ("local", "remote", "quiet")):
        yield dict(stage="amphibious", gate="destination", origin_altitude=3, target_altitude=target,
                   source_base=False, target_base=base, plan="combat", pods=pods, feedback=feedback)
    for alt, base, plan, pods, feedback in product((0, 2, 3, 7), (False, True), ("combat", "probe"),
                                                  (False, True), ("local", "remote", "quiet")):
        yield dict(stage="amphibious", gate="origin", origin_altitude=alt, target_altitude=3,
                   source_base=base, target_base=True, plan=plan, pods=pods, feedback=feedback)


def probe(oracle, v):
    tiles = bytearray(88)
    bases = bytearray()
    for i, (alt, base) in enumerate(((v["origin_altitude"], v["source_base"]),
                                     (v["target_altitude"], v["target_base"]))):
        tile = i*44
        tiles[tile], tiles[tile+2] = alt << 5, i+1
        struct.pack_into("<I", tiles, tile+8, 2 | int(base))
        if base:
            row = bytearray(308)
            struct.pack_into("<hh", row, 0, i*2, 0)
            row[4], row[6] = i+1, 4
            bases += row
    vehicles = bytearray(2*STRIDE)
    for slot in range(2):
        struct.pack_into("<hh", vehicles, slot*STRIDE, slot*2, 0)
        struct.pack_into("<h", vehicles, slot*STRIDE+10, slot+2)
        vehicles[slot*STRIDE+14] = slot+1
    design = bytearray(STRIDE)
    struct.pack_into("<I", design, 32, 8 if v["pods"] else 0)
    design[42] = 11 if v["plan"] == "probe" else 1
    pool = b"\0\0\0\0amphibious_pods\0\0\0"
    writable = [(SUBSTITUTION, bytes(80)), (0x009BB5C0, word(-1)), (0x009BB570, word(-1))]
    controls = [
        *map_data(4, 1, tiles), (VEHICLES, vehicles), (DESIGNS+2*STRIDE, design),
        (0x0094A379, bytes(1)), (0x009A64CC, word(len(bases)//308)), (0x009A64E8, word(2)),
        (0x0096C9F8+FACTION_STRIDE+2*4, word(0)),
        (0x00939284, word(2 if v["feedback"] == "remote" else 1)),
        (0x0093E904, word(int(v["feedback"] != "quiet"))), (0x009AB538+3*28, word(POOL+4)),
        (POOL, pool), (0x009B90DC, word(POOL)), (0x009B90E4, word(len(pool))),
        (0x009BBFEC, bytes(8)), *writable,
    ]
    if bases:
        controls.append((0x0097D040, bases))
    local = [(0x8, 0), (0x10, 1), (-0x48, 0), (-0x3C, 0), (-0x40, 1), (-0x14, 2),
             (-0x10, 0), (-0x38, 2), (-0x18, 0)]
    cpu = Checkpoints(oracle, FUNCTIONS, controls, [(a, a+len(b)) for a, b in writable], local)
    # Live stack lookup result is the defender on the destination square.
    cpu.until(0x5948F0, [0x594999], {"eax": 1, "edi": 2, "esi": 0})
    cpu.until(0x5949D8, [0x594A09], {"esi": 0, "esp": SP})
    gate = 0x595083 if v["gate"] == "destination" else 0x59573A
    dest = cpu.until(gate, [SEA_CONTINUE, SOURCE_CONTINUE, END_ORDER, *PROMPTS],
                     {"ebx": 1, "esi": 0, "edi": cpu.frame(-0x1C), "esp": SP})
    message = None
    if dest in PROMPTS:
        pointer = cpu.args(1)[0] - IMAGE_BASE
        if not 0 <= pointer < len(oracle.image)-16:
            raise ProbeError("invalid original message address")
        message = oracle.image[pointer:pointer+16].split(b"\0", 1)[0].decode("ascii")
        if message not in ("AMPHIBBASE", "NOTAMPHIB"):
            raise ProbeError("unexpected amphibious message")
    return {"source_water": cpu.frame(-0x54), "target_water": cpu.frame(-0x44),
            "target_base_slot": cpu.frame(-0x28), "triad": cpu.frame(-0x4C),
            "decision": "continue" if dest in (SEA_CONTINUE, SOURCE_CONTINUE) else "deny",
            "message": message,
            "substitution": cpu.read(SUBSTITUTION, 80).split(b"\0", 1)[0].decode("ascii")}
