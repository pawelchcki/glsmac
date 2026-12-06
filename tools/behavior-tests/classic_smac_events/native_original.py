"""Observe the capture decision and target stack writes inside Classic order_veh."""

import struct

from classic_smac.core import FACTION_STRIDE
from economy.blocks import Blocks
from original import ProbeError


ALGORITHM = "planet_events.native_capture.v1"
ENTRY = 0x5AD24A
STOPS = {
    0x5AD526: "stack_transferred",
    0x5AE97D: "capture_failed",
    0x5AE9B9: "agitated",
    0x5AE9F1: "ordinary_combat",
    0x5AEA56: "alternate_combat",
}
FUNCTIONS = (
    ("order_veh (capture gate through stack transfer)", ENTRY, 0x5AD52A),
    ("order_veh (capture failure flag)", 0x5AE969, 0x5AE981),
    ("order_veh (agitation boundary)", 0x5AE9B9, 0x5AE9BB),
    ("order_veh (ordinary combat boundary)", 0x5AE9F1, 0x5AE9F8),
    ("order_veh (alternate combat boundary)", 0x5AEA56, 0x5AEA5D),
    ("veh_speed", 0x5D9530, 0x5D9730),
    ("speed_proto", 0x5D9400, 0x5D9527),
    ("morale_veh", 0x5D8F50, 0x5D91BF),
    ("has_abil", 0x5D6310, 0x5D6330),
    ("facility bitfield", 0x51FC50, 0x51FC76),
    ("base_find", 0x4F9450, 0x4F9519),
    ("base_find_2", 0x4F9520, 0x4F95EA),
    ("log_say_2 (disabled)", 0x633DD0, 0x633E2C),
    ("CRT rand (fixture thread-local data)", 0x660A8D, 0x660AAF),
    ("morale_alien", 0x515D50, 0x515E0A),
    ("veh_skip", 0x5D9C80, 0x5D9C9F),
)
VEHS, BASES, PROTOS = 0x9951B0, 0x96F1B0, 0x9B01E8
TLS, STACK = 0x1100000, 0x1000000
ESP = STACK + 0x800

def word(value):
    return struct.pack("<I", value & 0xFFFFFFFF)


def fixture(values):
    faction = values["faction"]
    faction_offset = FACTION_STRIDE * faction
    rule_offset = 0x59C * faction
    stack = bytearray(4096)
    stack_fields = {0x20: faction, 0x24: 4, 0x28: 4, 0x34: values["target_slot"]}
    for offset, value in stack_fields.items():
        struct.pack_into("<i", stack, ESP - STACK + offset, value)

    # Slot 0 attacks. Native targets form a doubly linked list in slots 1..n.
    units = [2, *values["stack"]]
    vehicles = bytearray(52 * len(units))
    for slot, prototype in enumerate(units):
        offset = 52 * slot
        struct.pack_into("<hh", vehicles, offset, 2 if slot == 0 else 4, 4)
        struct.pack_into("<Hh", vehicles, offset + 8, values["target_flags"] if slot else 0,
                         prototype)
        vehicles[offset + 14] = values["target_owner"] if slot else faction
        vehicles[offset + 36] = 2 if slot else values["morale"]
        vehicles[offset + 38] = values["agitation_owner"] if slot else 0
        vehicles[offset + 40] = 0 if slot else values["moves_spent"]
        next_slot = slot + 1 if 0 < slot < len(units) - 1 else -1
        prev_slot = slot - 1 if slot > 1 else -1
        struct.pack_into("<hhh", vehicles, offset + 46, -1 if slot else 0, next_slot, prev_slot)

    # Base 0 is the attacker's home. Base 1 is on the target square. The
    # nearest friendly and nearest unrestricted searches run independently.
    bases = bytearray(2 * 304)
    for index, (x, y, owner, population) in enumerate(
            ((0, 0, faction, 4), (4, 4, values["near_owner"], values["near_pop"]))):
        struct.pack_into("<hhB", bases, 304 * index, x, y, owner)
        bases[304 * index + 6] = population
    nearest_friendly = 1 if faction == values["near_owner"] else 0
    struct.pack_into("<i", bases, 304 * nearest_friendly + 72, values["eco_damage"])
    prototypes = bytearray(20 * 52)
    for proto in set(units):
        # Distinct chassis for the attacking design and target land/sea/air designs.
        chassis = 0 if proto == 2 else (2 if proto in (9, 14) else 3 if proto == 10 else 1)
        weapon = 0 if proto == 2 else 1
        struct.pack_into("<BBBB", prototypes, 52 * proto + 36, chassis, weapon, 0, 1)
    chassis_table = bytearray(4 * 144)
    for index, triad in enumerate((values["triad"], 0, 1, 2)):
        struct.pack_into("<BB", chassis_table, index * 144 + 72, 1, triad)
    weapons = bytearray(32)
    weapons[8], weapons[24] = 1, 255
    target_proto = values["stack"][values["target_slot"] - 1]
    fixture_data = [
        (STACK, stack), (VEHS, vehicles), (BASES, bases), (PROTOS, prototypes),
        (0x9B70F8, chassis_table), (0x9B6FA8, weapons),
        (0x959FD4, word(2)), (0x9B8B14, word(1)), (0x91871C, word(-1)),
        (0x959FDC, word(values["turn"])), (TLS + 20, word(values["seed"])),
        (0x9C4400, word(0)), (0x959FE4, word(-1)), (0x9430D4, word(-1)),
        (0x9BA428, word(3)), (0x94929C, word(values["attack_flags"])),
        (0x95D43C + faction_offset, word(values["planet"])),
        (0x95D494 + faction_offset, word(values["base_planet"])),
        (0x95D9FC + faction_offset + target_proto, bytes([values["active"]])),
        (0x95D430 + faction_offset, word(0)), (0x95A9A0 + rule_offset, word(0)),
        (0x95A9D0 + rule_offset, word(values["faction_flags"])),
        (0x95A044, word(-1)), (0x95A094, word(-1)),
    ]
    for bit, address in ((2, 0x95A05C), (4, 0x95A040), (8, 0x95A068)):
        fixture_data.append((address, word(0 if values["installations"] & bit else -1)))
    mutable = ((STACK, STACK + len(stack)), (VEHS, VEHS + len(vehicles)),
               (TLS + 20, TLS + 24), (0x91871C, 0x918720), (0x959FE4, 0x959FE8))
    return fixture_data, mutable


def observe(oracle, values):
    initial, mutable = fixture(values)
    machine = Blocks(oracle.image, [f[1:] for f in FUNCTIONS], initial, mutable)
    regs = machine.registers
    cpu = machine.cpu
    for name, value in {"EBP": 52 * values["target_slot"], "ESP": ESP, "ESI": 0,
                        "EDI": 0, "EBX": values["target_owner"]}.items():
        cpu.reg_write(getattr(regs, "UC_X86_REG_" + name), value)

    def thread_data(cpu, address, size, _):
        # Supply the process environment at CRT rand's no-argument call to
        # _getptd. All RNG arithmetic, state updates and capture branches execute.
        cpu.reg_write(regs.UC_X86_REG_EAX, TLS)
        cpu.reg_write(regs.UC_X86_REG_EIP, address + size)

    cpu.hook_add(machine.uc.UC_HOOK_CODE, thread_data, begin=0x660A8D, end=0x660A8D)
    draws = []
    cpu.hook_add(machine.uc.UC_HOOK_CODE, lambda *_: draws.append(machine.reg("eax")),
                 begin=0x660AAE, end=0x660AAE)
    for address in STOPS:
        cpu.hook_add(machine.uc.UC_HOOK_CODE, lambda *_: cpu.emu_stop(), begin=address, end=address)
    try:
        cpu.emu_start(ENTRY, 0, timeout=1_000_000, count=20_000)
    except machine.uc.UcError as error:
        raise ProbeError(f"capture stopped at {machine.reg('eip'):#x}: {error}") from error
    if machine.failure or machine.reg("eip") not in STOPS:
        raise ProbeError(machine.failure or "capture did not reach a declared boundary")
    targets = []
    for slot in range(1, len(values["stack"]) + 1):
        row = machine.read(VEHS + 52 * slot, 52)
        targets.append({"owner": row[14], "morale": row[36], "moves_spent": row[40],
                        "flags": struct.unpack_from("<H", row, 8)[0],
                        "home": struct.unpack_from("<h", row, 46)[0]})
    return {"checkpoint": STOPS[machine.reg("eip")], "targets": targets,
            "random_draws": draws, "final_seed": struct.unpack("<I", machine.read(TLS + 20, 4))[0]}
