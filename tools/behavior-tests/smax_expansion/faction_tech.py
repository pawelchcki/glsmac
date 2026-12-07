"""Bounded original TECHSHARE propagation and conquest-tech decision checkpoints."""

import struct

from economy.blocks import Blocks
from original import FACTION_STRIDE, OriginalOracle, ProbeError, _integer
from protocol import ProtocolError, _fields


SHARE = ("tech_achieved (faction sharing scan)", 0x5BC253, 0x5BC42F)
CONQUEST = ("capture_base (first tech award or research credit)", 0x50D9CA, 0x50DA86)
HAS_TECH = ("has_tech", 0x5B9F20, 0x5B9F89)
FUNCTIONS = (SHARE, CONQUEST)
SHARE_CALL, CONQUEST_CALL = 0x5BC3FF, 0x50DA66
SHARE_COUNT = 0x5BC3EF
STACK, EBP, ESP = 0x01000000, 0x01000100, 0x01000080
RULE_STRIDE = 0x59C
TECH_IDS = (0, 1, 80, 87)
SLOTS = range(1, 8)


def validate(data):
    operation = data["operation"]
    if operation == "tech_share":
        bounds = {"source": (1, 7), "recipient": (1, 7), "tech": (0, 87), "threshold": (0, 7),
                  "owners": (0, 254), "pacts": (0, 254), "infiltrated": (0, 254),
                  "aliens": (0, 254), "guild_owner": (-1, 7), "governor": (-1, 7)}
        booleans = ("techshare", "expansion")
    elif operation == "tech_conquest":
        bounds = {"captor": (1, 7), "victim": (1, 7), "population": (1, 64),
                  "tech_ranking": (0, 180), "research": (0, 100000),
                  "victim_techs": (0, 15), "captor_techs": (0, 15)}
        booleans = ("techsteal", "spoils")
    else:
        raise ProtocolError("unknown faction technology checkpoint")
    _fields(data, {*bounds, *booleans, "operation"})
    for key, (low, high) in bounds.items():
        _integer(data[key], low, high, key)
    if any(type(data[key]) is not bool for key in booleans):
        raise ProtocolError("expected boolean rule switches")
    if operation == "tech_share":
        if any(data[key] & 1 for key in ("owners", "pacts", "infiltrated", "aliens")):
            raise ProtocolError("faction masks use playable slots")
        if data["source"] == data["recipient"] or not data["owners"] & (1 << data["source"]):
            raise ProtocolError("expected distinct source/recipient and a tech owned by the source")
        if data["guild_owner"] == 0 or data["governor"] == 0:
            raise ProtocolError("use -1 or a playable slot for governor and Guild control")
    elif data["captor"] == data["victim"]:
        raise ProtocolError("capture must change owners")
    return data


def word(addr, value):
    return addr, struct.pack("<i", value)


def run_checkpoint(oracle, function, fixture, registers, stack_fields, callsite, *,
                   dependencies=(), writable=(), watch=None):
    """Stop before a nested award call or at the normal continuation of the block."""
    _, entry, end = function
    stack = bytearray(512)
    for offset, value in stack_fields.items():
        struct.pack_into("<i", stack, EBP - STACK + offset, value)
    machine = Blocks(oracle.image, ((entry, end), *dependencies), [*fixture, (STACK, stack)],
                     ((STACK, STACK + len(stack)), *writable))
    if watch is not None:
        address, sample = watch
        machine.cpu.hook_add(machine.uc.UC_HOOK_CODE, lambda *_: sample(machine),
                             begin=address, end=address)
    machine.cpu.hook_add(machine.uc.UC_HOOK_CODE, lambda cpu, *_: cpu.emu_stop(),
                         begin=callsite, end=callsite)
    for name, value in (registers | {"EBP": EBP, "ESP": ESP}).items():
        machine.cpu.reg_write(getattr(machine.registers, "UC_X86_REG_" + name), value)
    try:
        machine.cpu.emu_start(entry, end, timeout=1_000_000, count=20_000)
    except machine.uc.UcError as error:
        raise ProbeError(f"technology checkpoint failed at {machine.reg('eip'):#x}: {error}") from error
    if machine.failure or machine.reg("eip") not in (callsite, end):
        raise ProbeError(machine.failure or "technology checkpoint did not reach either boundary")
    return machine


def share(oracle, data):
    tech, recipient = data["tech"], data["recipient"]
    fixture = [
        word(0x9A6488, data["expansion"]), word(0x9A6614, data["governor"]),
        word(0x9A6524, 0 if data["guild_owner"] != -1 else -1),
        (0x97D044, bytes([max(0, data["guild_owner"])])),
        (0x94F37C + 44 * tech, struct.pack("<ii", -1, -1)),
        (0x9A6670 + tech, bytes([data["owners"]])),
    ]
    for slot in SLOTS:
        bit = 1 << slot
        flag = 0x80 if data["aliens"] & bit else 0
        if slot == recipient and data["techshare"]:
            flag |= 0x20
        rule = RULE_STRIDE * slot
        relation = (1 if data["pacts"] & bit else 0) | (0x1000 if data["infiltrated"] & bit else 0)
        fixture.extend((word(0x946F50 + rule, data["threshold"] if slot == recipient else 0),
                        word(0x946F58 + rule, flag),
                        word(0x96C9F8 + FACTION_STRIDE * recipient + 4 * slot, relation)))
    counts = []
    machine = run_checkpoint(
        oracle, SHARE, fixture, {"EBX": tech},
        {0x08: data["source"], 0x10: 44 * tech, -0x10: 1 << data["source"]}, SHARE_CALL,
        watch=(SHARE_COUNT, lambda m: counts.append(m.i32(EBP + 0x14))))
    if len(counts) > 1:
        raise ProbeError("unexpected additional share recipient")
    award = None
    if machine.reg("eip") == SHARE_CALL:
        args = struct.unpack("<4i", machine.read(machine.reg("esp"), 16))
        award = dict(zip(("recipient", "tech", "source", "sharing_flag"), args))
    return {"counted_owners": counts[0] if counts else None, "share_call": award}


def conquest(oracle, data):
    captor, victim = data["captor"], data["victim"]
    accumulated = 0x96CDA8 + captor * FACTION_STRIDE
    rows = []
    for index, tech in enumerate(TECH_IDS):
        owners = 0
        for key, slot in (("captor_techs", captor), ("victim_techs", victim)):
            if data[key] & (1 << index):
                owners |= 1 << slot
        rows.append({"id": tech, "prerequisites": [-1, -1], "owners": owners})
    fixture = [
        *OriginalOracle.technology_fixture(rows),
        word(0x9A649C, 0x4000 if data["spoils"] else 0),
        word(0x946F58 + captor * RULE_STRIDE, 0x10 if data["techsteal"] else 0),
        (0x97D046, bytes([data["population"]])),
        word(0x96CD3C + captor * FACTION_STRIDE, data["tech_ranking"]),
        word(accumulated, data["research"]),
    ]
    machine = run_checkpoint(
        oracle, CONQUEST, fixture, {"EBX": captor * RULE_STRIDE},
        {0x08: 0, 0x0C: captor, -4: victim, -0x20: captor * FACTION_STRIDE}, CONQUEST_CALL,
        dependencies=(HAS_TECH[1:],), writable=((accumulated, accumulated + 4),))
    steal = None
    if machine.reg("eip") == CONQUEST_CALL:
        args = struct.unpack("<3i", machine.read(machine.reg("esp"), 12))
        steal = dict(zip(("captor", "victim", "mode"), args))
    return {"steal_call": steal, "research": machine.i32(accumulated)}


def observe(oracle, data):
    return share(oracle, data) if data["operation"] == "tech_share" else conquest(oracle, data)
