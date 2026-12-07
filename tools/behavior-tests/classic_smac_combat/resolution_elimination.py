"""Observe Classic roster compaction and stack casualties from entry to return."""
import struct

from classic_smac import combat as layout
from classic_smac_deep.interception import LIFT_X, LIFT_ID, LIFT_Y, INTERCEPT_FUNCTIONS
from combat_tactical.elimination import PLANS
from original import ProbeError
from .checkpoints import (
    DESIGNS, SENTINEL, SP, STRIDE, TILES, VEHICLES, Checkpoints, map_data, word,
)

KILL = ("battle_kill", 0x519DB0, 0x51A15B)
STACK_KILL = ("battle_kill_stack", 0x51A160, 0x51A1E2)
FUNCTIONS = (
    KILL, STACK_KILL, ("veh_kill", 0x5D89F0, 0x5D8C35), INTERCEPT_FUNCTIONS[4],
    INTERCEPT_FUNCTIONS[-1], ("logging guard", 0x633DD0, 0x633E2C),
    ("BaseWin_check_loc", 0x4209E0, 0x420A97), ("BaseWin_check_base", 0x4209A0, 0x4209DC),
    ("Win_is_visible", 0x610D10, 0x610D36), layout.BASIC_DEPENDENCIES[1],
    ("morale_alien", 0x515D50, 0x515E0A),
)
COUNT = 0x959FD0
COUNTERS = 0x03005000
ACTIVE, LOSSES, COMBAT_TOTAL = 0x95D9FC, 0x95DDFC, 0x95E1FC
SELECTIONS = (0x9430DC, 0x9430E0, 0x8D0854, 0x8D085C, 0x959FE4)
FACTION_STRIDE = layout.FACTION_STRIDE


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
                (0x949308, word(0)), (0x9C4400, word(0)), (0x6C73AC, bytes(1)),
                (0x959FDC, word(v["turn"])), (0x95D380 + FACTION_STRIDE, word(0))]
    writable = [(VEHICLES, vehicles), (COUNT, word(size)), (COUNTERS, bytes(12)),
                *((address, bytes(4)) for address in (LIFT_X, LIFT_ID, LIFT_Y))]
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
