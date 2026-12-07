"""Observe Classic water entry, assault eligibility and native message dispatch."""
import struct

from classic_smac.combat import FACTION_STRIDE
from classic_smac_combat.checkpoints import DESIGNS, SP, STRIDE, VEHICLES, map_data, word
from classic_smac_combat.resolution_frame import BattleFrame
from original import IMAGE_BASE, ProbeError

FUNCTIONS = (
    ("order_veh, map and target", 0x5ABF99, 0x5AC04E),
    ("actor triad", 0x5AC098, 0x5AC0CD),
    ("sea destination", 0x5AC767, 0x5AC7DC), ("hostile sea base", 0x5AC9A2, 0x5AC9CA),
    ("water origin", 0x5ACE13, 0x5ACEAB), ("sea restriction", 0x5ADF60, 0x5ADFA9),
    ("landing restriction", 0x5AE642, 0x5AE6F5), ("sea continuation", 0x5ACA45, 0x5ACA49),
    ("order exit", 0x5B1203, 0x5B1209), ("base_at", 0x4F9320, 0x4F944C),
    ("has_abil", 0x5D6310, 0x5D6330), ("abil_index", 0x597D70, 0x597D84),
    ("parse_say", 0x633880, 0x633902), ("label lookup", 0x62E860, 0x62E87B),
)
PROMPTS = {0x5AE6D3, 0x5AE6F0}
SEA_CONTINUE = 0x5ACA45
SOURCE_CONTINUE = 0x5ACEA4
END_ORDER = 0x5B1203
POOL = 0x03005000
SUBSTITUTION = 0x009C39F4


def probe(oracle, v):
    tiles = bytearray(88)
    bases = bytearray()
    for i, (alt, base) in enumerate(((v["origin_altitude"], v["source_base"]),
                                     (v["target_altitude"], v["target_base"]))):
        tile = i*44
        tiles[tile], tiles[tile+2] = alt << 5, i+1
        struct.pack_into("<I", tiles, tile+8, 2 | int(base))
        if base:
            row = bytearray(304)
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
    writable = [(SUBSTITUTION, bytes(80)), (0x009C39CC, word(-1)), (0x009C397C, word(-1))]
    controls = [
        *map_data(4, 1, tiles), (VEHICLES, vehicles), (DESIGNS+2*STRIDE, design),
        (0x009B7141, bytes(1)), (0x00959FD4, word(len(bases)//304)), (0x00959FF0, word(2)),
        (0x0095D1C0+FACTION_STRIDE+2*4, word(0)),
        (0x009430D4, word(2 if v["feedback"] == "remote" else 1)),
        (0x0094929C, word(int(v["feedback"] != "quiet"))), (0x009B6C68+3*28, word(POOL+4)),
        (POOL, pool), (0x009C159C, word(POOL)), (0x009C15A4, word(len(pool))),
        (0x009C43F8, bytes(8)), *writable,
    ]
    if bases:
        controls.append((0x0096F1B0, bases))
    local = [(0x20, 1), (0x5C, 0), (0x44, 0), (0x28, 2),
             (0x24, 0), (0x3C, 2), (0x30, 0)]
    cpu = BattleFrame(oracle, FUNCTIONS, controls, [(a, a+len(b)) for a, b in writable], local)
    # Live stack lookup result is the defender on the destination square.
    cpu.until(0x5ABF99, [0x5AC049], {"eax": 1, "ebp": 2, "esi": 0, "edi": 1, "esp": SP-12})
    cpu.until(0x5AC098, [0x5AC0CB], {"edi": 0, "esp": SP})
    gate = 0x5AC767 if v["gate"] == "destination" else 0x5ACE13
    dest = cpu.until(gate, [SEA_CONTINUE, SOURCE_CONTINUE, END_ORDER, *PROMPTS],
                     {"ebx": 1, "edi": 0, "ebp": cpu.slot(0x38), "esp": SP})
    message = None
    if dest in PROMPTS:
        pointer = cpu.args(1)[0] - IMAGE_BASE
        if not 0 <= pointer < len(oracle.image)-16:
            raise ProbeError("invalid original message address")
        message = oracle.image[pointer:pointer+16].split(b"\0", 1)[0].decode("ascii")
        if message not in ("AMPHIBBASE", "NOTAMPHIB"):
            raise ProbeError("unexpected amphibious message")
    return {"source_water": cpu.slot(0x6C), "target_water": cpu.slot(0x50),
            "target_base_slot": cpu.slot(0x2C), "triad": cpu.slot(0x60),
            "decision": "continue" if dest in (SEA_CONTINUE, SOURCE_CONTINUE) else "deny",
            "message": message,
            "substitution": cpu.read(SUBSTITUTION, 80).split(b"\0", 1)[0].decode("ascii")}
