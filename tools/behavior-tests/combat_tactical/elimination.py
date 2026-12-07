"""Call the original battle_kill and battle_kill_stack through veh_kill's return."""

from itertools import product
import struct

from combat_tactical.checkpoints import (
    DESIGNS, SENTINEL, SP, STRIDE, TILES, VEHICLES, Checkpoints, map_data, table, word,
)
from original import FACTION_STRIDE, ProbeError, _integer
from protocol import ProtocolError, _fields

KILL = ("battle_kill", 0x505D80, 0x50612A)
STACK_KILL = ("battle_kill_stack", 0x506130, 0x5061AE)
FUNCTIONS = (
    KILL, STACK_KILL, ("veh_kill", 0x5C08C0, 0x5C0AF4), ("veh_lift", 0x5BFFA0, 0x5C007F),
    ("bit_set", 0x591D60, 0x591DA2), ("logging guard", 0x6262F0, 0x62634C),
    ("memmove aligned entry", 0x645930, 0x64596C), ("memmove return", 0x645A88, 0x645A8F),
    ("BaseWin_check_loc", 0x41A7E0, 0x41A8A7), ("BaseWin_check_base", 0x41A7A0, 0x41A7DF),
    ("Win_is_visible", 0x5F7E90, 0x5F7EB6), ("morale_veh", 0x5C0E40, 0x5C1143),
    ("morale_alien", 0x501350, 0x5014F1),
)
COUNT = 0x009A64C8
COUNTERS = 0x03005000
ACTIVE, LOSSES, COMBAT_TOTAL = 0x0096D238, 0x0096D638, 0x0096DA38
SELECTIONS = (0x0093928C, 0x00939290, 0x008C6B2C, 0x008C6B34, 0x009A64DC)
PLANS = {"combat": 1, "former": 9, "probe": 11, "native": 1}


def validate(v):
    _fields(v, {"stage", "operation", "layout", "profiles", "target", "reverse", "turn"})
    if v["stage"] != "elimination" or v["operation"] not in ("unit", "stack"):
        raise ProtocolError("unknown elimination stage or operation")
    if v["layout"] not in ("attacker_first", "interleaved", "attacker_last"):
        raise ProtocolError("unknown roster layout")
    p = v["profiles"]
    if (type(p) is not list or not 1 <= len(p) <= 5
            or any(type(i) is not str or i not in PLANS for i in p)):
        raise ProtocolError("expected one to five defender profiles")
    if "native" in p and any(i != "native" for i in p):
        raise ProtocolError("wild stacks must have one owner")
    if type(v["reverse"]) is not bool:
        raise ProtocolError("reverse must be boolean")
    _integer(v["target"], 0, len(p)-1, "target")
    _integer(v["turn"], 0, 500, "turn")


def rows():
    for profiles in (["combat"], ["combat", "former"], ["probe", "combat", "former"],
                     ["former", "combat", "probe", "combat", "former"], ["native", "native"]):
        turns = (0, 45, 170, 330) if profiles[0] == "native" else (100,)
        for operation, layout, reverse, target, turn in product(("unit", "stack"),
                ("attacker_first", "interleaved", "attacker_last"), (False, True), range(len(profiles)), turns):
            if reverse and len(profiles) == 1:
                continue
            yield dict(stage="elimination", operation=operation, layout=layout, profiles=profiles,
                       target=target, reverse=reverse, turn=turn)


def probe(oracle, v):
    profiles = v["profiles"]
    order = list(range(len(profiles)))
    if v["layout"] == "attacker_first":
        order = ["attacker", *order, "bystander"]
    elif v["layout"] == "attacker_last":
        order = ["bystander", *order, "attacker"]
    else:
        order = [order[0], "attacker", *order[1:], "bystander"]
    size = len(order)
    atk, bystander = order.index("attacker"), order.index("bystander")
    target = order.index(v["target"])
    links = [order.index(i) for i in range(len(profiles))]
    if v["reverse"]:
        links.reverse()

    vehicles = bytearray(STRIDE * size)
    designs = bytearray(STRIDE * size)
    owner = 0 if profiles[0] == "native" else 2
    combat_counts = [0]*3
    active = [bytearray(size) for _ in range(3)]
    for slot, member in enumerate(order):
        if member in ("attacker", "bystander"):
            faction, x, plan = 1, (0 if member == "attacker" else 4), 1
            prev_slot = next_slot = -1
        else:
            faction, x, plan = owner, 2, PLANS[profiles[member]]
            position = links.index(slot)
            prev_slot = links[position - 1] if position else -1
            next_slot = links[position + 1] if position < len(links)-1 else -1
        at = slot*STRIDE
        struct.pack_into("<hh", vehicles, at, x, 0)
        struct.pack_into("<h", vehicles, at+10, slot)
        vehicles[at+14] = faction
        struct.pack_into("<hhh", vehicles, at+46, -1, next_slot, prev_slot)
        designs[at+42] = plan
        combat_counts[faction] += plan <= 7
        active[faction][slot] = 1

    tiles = bytearray(3*44)
    for i, faction in enumerate((1, owner, 1)):
        tiles[i*44], tiles[i*44+2] = 0x60, faction
        struct.pack_into("<I", tiles, i*44+8, 2)
    controls = [(DESIGNS, designs), *map_data(6, 1, tiles),
                (0x0093F660, word(0)), (0x009BBFF8, word(0)), (0x006A76C4, bytes(1)),
                (0x009A64D4, word(v["turn"])), (0x0096CBB8+FACTION_STRIDE, word(0)),
                (0x00946138+4, word(0)), table(oracle.image, 0x645A78, 4)]
    writable = [(VEHICLES, vehicles), (COUNT, word(size)), (COUNTERS, bytes(12)),
                (0x009B2278, bytes(4)), (0x009B2280, bytes(8))]
    for addr, selected in zip(SELECTIONS, (target, atk, bystander, links[-1], atk), strict=True):
        writable.append((addr, word(selected)))
    for f in range(3):
        base = f*FACTION_STRIDE
        writable.extend(((ACTIVE+base, active[f]), (LOSSES+base, bytes(2*size)),
                         (COMBAT_TOTAL+base, word(combat_counts[f]))))
    mutable = [(addr, addr+len(data)) for addr, data in writable] + [(TILES+52, TILES+56)]
    cpu = Checkpoints(oracle, FUNCTIONS, controls+writable, mutable,
                      arguments=(target, COUNTERS, COUNTERS+4, COUNTERS+8, atk, 1))
    # Read the identifier from the live roster before each original deletion.
    removal_order = []

    def observe_removal():
        victim_slot = cpu.args(2)[1]
        tag, = struct.unpack("<h", cpu.read(VEHICLES+victim_slot*STRIDE+10, 2))
        removal_order.append(tag)

    cpu.watch[KILL[1]] = observe_removal
    entry = KILL if v["operation"] == "unit" else STACK_KILL
    cpu.until(entry[1], [SENTINEL])
    remaining = cpu.i32(COUNT)
    if not 0 <= remaining <= size or cpu.reg("esp") != SP + 4:
        raise ProbeError("invalid post-elimination roster count or caller stack")
    survivors = []
    for slot in range(remaining):
        row = cpu.read(VEHICLES + slot*STRIDE, STRIDE)
        x, y = struct.unpack_from("<hh", row)
        tag, = struct.unpack_from("<h", row, 10)
        next_slot, prev_slot = struct.unpack_from("<hh", row, 48)
        survivors.append(dict(original_slot=tag, faction=row[14], xy=[x, y],
                              next=next_slot, previous=prev_slot))
    return dict(removal_order=removal_order, survivors=survivors, vehicle_count=remaining,
                single_kill_result=cpu.reg("eax") if v["operation"] == "unit" else None,
                counters=list(struct.unpack("<3i", cpu.read(COUNTERS, 12))),
                selected_ids=[cpu.i32(addr) for addr in SELECTIONS],
                tile_items=[cpu.i32(TILES+44*i+8) for i in range(3)],
                active=[list(cpu.read(ACTIVE+f*FACTION_STRIDE, size)) for f in range(3)],
                lost=[list(struct.unpack("<"+"H"*size, cpu.read(LOSSES+f*FACTION_STRIDE, 2*size)))
                      for f in range(3)],
                combat_totals=[cpu.i32(COMBAT_TOTAL+f*FACTION_STRIDE) for f in range(3)])
