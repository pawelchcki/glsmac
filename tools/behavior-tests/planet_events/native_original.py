"""Observe the capture decision and target stack writes inside SMAX order_veh."""

import struct

from combat.trace_runner import run_adapter
from economy.blocks import Blocks
from original import FACTION_STRIDE, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "planet_events.native_capture.v1"
ENTRY = 0x595BE6
STOPS = {
    0x595ECA: "stack_transferred",
    0x5971E2: "capture_failed",
    0x597216: "agitated",
    0x59724D: "ordinary_combat",
    0x59729D: "alternate_combat",
}
FUNCTIONS = (
    ("order_veh (capture gate through stack transfer)", ENTRY, 0x595ECD),
    ("order_veh (capture failure flag)", 0x5971CE, 0x5971E5),
    ("order_veh (agitation boundary)", 0x597216, 0x597218),
    ("order_veh (ordinary combat boundary)", 0x59724D, 0x597250),
    ("order_veh (alternate combat boundary)", 0x59729D, 0x5972A0),
    ("veh_speed", 0x5C1540, 0x5C1752),
    ("speed_proto", 0x5C13B0, 0x5C1532),
    ("morale_veh", 0x5C0E40, 0x5C1143),
    ("has_abil", 0x5BF1F0, 0x5BF310),
    ("facility bitfield", 0x50BA00, 0x50BA27),
    ("base_find", 0x4E3B80, 0x4E3C5F),
    ("base_find_2", 0x4E3C60, 0x4E3D4B),
    ("abs", 0x644F3A, 0x644F45),
    ("log_say_2 (disabled)", 0x6262F0, 0x62634C),
    ("CRT rand (fixture thread-local data)", 0x64601D, 0x64603F),
    ("morale_alien", 0x501350, 0x5014F1),
    ("veh_skip", 0x5C1D20, 0x5C1D42),
)
VEHS, BASES, PROTOS = 0x952828, 0x97D040, 0x9AB868
TLS, STACK = 0x1100000, 0x1000000
EBP, ESP = STACK + 0xE00, STACK + 0xD00
NATIVE_TYPES = (8, 9, 10, 14, 15)
TARGET_TYPES = (7, *NATIVE_TYPES, 19)
BOUNDS = {
    "faction": (1, 7), "target_owner": (0, 7), "triad": (0, 2), "attack_flags": (0, 255),
    "planet": (-4, 8), "base_planet": (-4, 8), "active": (0, 255),
    "morale": (0, 6), "moves_spent": (0, 255), "faction_flags": (0, 0xFFFFFFFF),
    "target_flags": (0, 65535), "agitation_owner": (0, 7), "eco_damage": (0, 255),
    "near_pop": (1, 64), "near_owner": (1, 7), "installations": (0, 15),
    "turn": (0, 1000), "seed": (0, 0xFFFFFFFF),
}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported native capture contract")
    values = case["input"]
    _fields(values, {*BOUNDS, "stack", "target_slot"})
    for key, (low, high) in BOUNDS.items():
        _integer(values[key], low, high, key)
    stack = values["stack"]
    if (not isinstance(stack, list) or not 1 <= len(stack) <= 8 or
            any(type(proto) is not int or proto not in TARGET_TYPES for proto in stack)):
        raise ProtocolError("expected one to eight supported target prototypes")
    if len(stack) > 1 and any(proto not in NATIVE_TYPES for proto in stack):
        raise ProtocolError("artifact and tower are single-target controls")
    _integer(values["target_slot"], 1, len(stack), "target_slot")
    if values["target_owner"] == values["faction"]:
        raise ProtocolError("target owner must differ from attacker")
    return values


def word(value):
    return struct.pack("<I", value & 0xFFFFFFFF)


def fixture(values):
    faction = values["faction"]
    faction_offset = FACTION_STRIDE * faction
    rule_offset = 0x59C * faction
    stack = bytearray(4096)
    stack_fields = {8: 0, 16: faction, -0x10: 4, -0x14: 4, -0x18: 0,
                    -0x20: values["target_slot"]}
    for offset, value in stack_fields.items():
        struct.pack_into("<i", stack, EBP - STACK + offset, value)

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
    bases = bytearray(2 * 308)
    for index, (x, y, owner, population) in enumerate(
            ((0, 0, faction, 4), (4, 4, values["near_owner"], values["near_pop"]))):
        struct.pack_into("<hhB", bases, 308 * index, x, y, owner)
        bases[308 * index + 6] = population
    nearest_friendly = 1 if faction == values["near_owner"] else 0
    struct.pack_into("<i", bases, 308 * nearest_friendly + 72, values["eco_damage"])
    if values["installations"] & 1:
        bases[140 + 35 // 8] |= 1 << (35 % 8)  # Brood Pit in home base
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
        (0x94A330, chassis_table), (0x94AE60, weapons),
        (0x9A64CC, word(2)), (0x94988C, word(1)), (0x90EA04, word(-1)),
        (0x9A64D4, word(values["turn"])), (TLS + 20, word(values["seed"])),
        (0x9BBFF8, word(0)), (0x9A64DC, word(-1)), (0x939284, word(-1)),
        (0x949738, word(3)), (0x93E904, word(values["attack_flags"])),
        (0x96CC74 + faction_offset, word(values["planet"])),
        (0x96CCCC + faction_offset, word(values["base_planet"])),
        (0x96D238 + faction_offset + target_proto, bytes([values["active"]])),
        (0x96CC68 + faction_offset, word(0)), (0x946F28 + rule_offset, word(0)),
        (0x946F58 + rule_offset, word(values["faction_flags"])),
        (0x9A653C, word(-1)), (0x9A65A0, word(-1)),
    ]
    for bit, address in ((2, 0x9A6554), (4, 0x9A6538), (8, 0x9A6560)):
        fixture_data.append((address, word(0 if values["installations"] & bit else -1)))
    mutable = ((STACK, STACK + len(stack)), (VEHS, VEHS + len(vehicles)),
               (TLS + 20, TLS + 24), (0x90EA04, 0x90EA08), (0x9A64DC, 0x9A64E0))
    return fixture_data, mutable


def observe(oracle, values):
    initial, mutable = fixture(values)
    machine = Blocks(oracle.image, [f[1:] for f in FUNCTIONS], initial, mutable)
    regs = machine.registers
    cpu = machine.cpu
    for name, value in {"EBP": EBP, "ESP": ESP, "ESI": 0, "EDI": values["target_owner"],
                        "EBX": 52 * values["target_slot"]}.items():
        cpu.reg_write(getattr(regs, "UC_X86_REG_" + name), value)

    def thread_data(cpu, address, size, _):
        # Supply the process environment at CRT rand's no-argument call to
        # _getptd. All RNG arithmetic, state updates and capture branches execute.
        cpu.reg_write(regs.UC_X86_REG_EAX, TLS)
        cpu.reg_write(regs.UC_X86_REG_EIP, address + size)

    cpu.hook_add(machine.uc.UC_HOOK_CODE, thread_data, begin=0x64601D, end=0x64601D)
    draws = []
    cpu.hook_add(machine.uc.UC_HOOK_CODE, lambda *_: draws.append(machine.reg("eax")),
                 begin=0x64603E, end=0x64603E)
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


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
