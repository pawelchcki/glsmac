"""Observe specialist chooser gates, assignment, income and mood in GOG SMAX 2.0."""

from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from economy import economy_energy_original as energy
from economy import economy_garrison_original as garrison
from economy.blocks import Blocks
from economy.reference_runner import run_contract
from original import FACTION_STRIDE, FUNCTIONS as ORIGINAL_FUNCTIONS, HAS_TECH, ProbeError, _fields, _integer
from original import TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from protocol import ProtocolError

ALGORITHM = "base_lifecycle.specialists.v1"
# Fixture data for the seven stock CITIZENS rows, in executable index order.
# Each row has its prerequisite, retirement tech and economy/psych/labs points.
ROLES = {
    "technician": (-1, 10, 3, 0, 0),
    "doctor": (-1, 47, 0, 2, 0),
    "librarian": (32, 41, 0, 0, 3),
    "engineer": (10, -2, 3, 0, 2),
    "empath": (47, 64, 2, 2, 0),
    "thinker": (41, 64, 0, 1, 3),
    "transcend": (64, -2, 2, 2, 4),
}
TECHS = (10, 32, 41, 47, 64)
NAMES = tuple(ROLES)
CITIZENS = 0x946020
ROW_SIZE = 28
MINIMUM_SIZE = 0x949764
BEST = ("best_specialist", 0x4E4020, 0x4E4090)
CHOOSER = ("specialist dialog row gate", 0x40AA39, 0x40AAA3)
SHOW_ROW, SKIP_ROW = 0x40AAA3, 0x40ABC4
GOLDEN_AGE = ("base upkeep Golden Age decision", 0x4F5CE0, 0x4F5D0A)
QUALIFIES, ORDINARY = 0x4F5D0A, 0x4F5D62
AFTER_SPECIALISTS = 0x4EBC20
RETURN = 0x4EC3A6
FUNCTIONS = (
    BEST, CHOOSER, GOLDEN_AGE, ORIGINAL_FUNCTIONS[HAS_TECH],
    ("base_energy", energy.ENTRY, RETURN),
    ("energy inefficiency", *energy.CODE[1]), ("abs", *energy.CODE[3]),
    *[f for f in garrison.FUNCTIONS if f[0] != "base_support"],
)
DEPENDENCIES = [ROOT / "economy" / name for name in (
    "blocks.py", "economy_energy_original.py", "economy_garrison_original.py",
)]


def validate_input(data):
    _fields(data, {"known_techs", "population", "minimum_size", "jobs", "overflow",
                   "difficulty", "social_talent", "edited_slot"})
    for key, low, high in (("population", 1, 64), ("minimum_size", 1, 16),
                           ("overflow", 0, 48), ("difficulty", 0, 5), ("social_talent", -3, 3)):
        _integer(data[key], low, high, key)
    known = data["known_techs"]
    if (type(known) is not list or any(type(t) is not int or t not in TECHS for t in known)
            or known != sorted(set(known))):
        raise ProtocolError("known_techs must be an ascending list of distinct specialist tech IDs")
    jobs = data["jobs"]
    if (type(jobs) is not list or len(jobs) > 16
            or any(type(job) is not str or job not in ROLES for job in jobs)):
        raise ProtocolError("jobs must list at most 16 stock specialist names")
    if data["overflow"] and len(jobs) != 16:
        raise ProtocolError("overflow requires 16 explicitly assigned specialists")
    total = len(jobs) + data["overflow"]
    if total > data["population"]:
        raise ProtocolError("specialist count exceeds population")
    if data["edited_slot"] is not None:
        _integer(data["edited_slot"], 0, total - 1, "edited_slot")


def fixture(data):
    setup, mutable = energy.fixture(dict(width=16, base_xy=[0, 0], hq_xy=[0, 0], faction_id=1,
                                        intake=0, flat=True, efficiency=0, convoy_in=0, convoy_out=0,
                                        psych_tenths=0, labs_tenths=0, facilities=[]))
    fields = dict(setup)
    base = fields[energy.BASE]
    base[6] = data["population"]
    jobs = data["jobs"]
    struct.pack_into("<i", base, 124, len(jobs) + data["overflow"])
    for i, job in enumerate(jobs):
        base[132 + i // 2] |= NAMES.index(job) << (4 * (i % 2))
    factions = fields[energy.FACTIONS]
    for address, value in ((0x96C9E8, data["difficulty"]), (0x96CC38, data["social_talent"]),
                           (0x96DA3C, 1)):
        struct.pack_into("<i", factions, address + FACTION_STRIDE - energy.FACTIONS, value)

    citizens = bytearray(len(ROLES) * ROW_SIZE)
    for i, row in enumerate(ROLES.values()):
        struct.pack_into("<5i", citizens, i * ROW_SIZE + 8, *row)
    owners = bytearray(89)
    for tech in data["known_techs"]:
        owners[tech] = 2
    tiles = bytearray(44 * 8)
    tiles[0], tiles[2], tiles[8] = 0x60, 1, 1  # base tile, no vehicle stack
    fields.update({
        CITIZENS: citizens, MINIMUM_SIZE: energy.word(data["minimum_size"]),
        TECH_TABLE: bytes(89 * TECH_STRIDE), TECH_OWNERS: owners,
        0x946A50 + 1436: bytes(1436), garrison.TILES: tiles,
        0x9A64E8: energy.word(2), 0x9A64C8: energy.word(0), 0x93F660: energy.word(0),
        0x94A30C: energy.word(garrison.TILES), 0x949870: energy.word(4), 0x949874: energy.word(4),
        0x68FAF0: energy.word(2), 0x949888: energy.word(56), 0x90E980: energy.word(0),
    })
    for address in garrison.ROWS.values():
        fields[address] = bytes(20)
        mutable.append((address, address + 20))
    for offset, size in ((132, 8), (280, 12)):
        mutable.append((energy.BASE + offset, energy.BASE + offset + size))
    # A full call's return word and a separate frame for the dialog row gate.
    stack = bytearray(fields[energy.STACK])
    struct.pack_into("<I", stack, 508, RETURN)
    fields[energy.STACK] = stack
    return fields.items(), mutable


def checkpoint(machine, entry, stops, *, instruction_limit=2000):
    """Stop before one of the designated original destinations."""
    cpu = machine.cpu
    cpu.ctl_exits_enabled(True)
    try:
        cpu.ctl_set_exits(stops)
        cpu.emu_start(entry, 0, timeout=1_000_000, count=instruction_limit)
    except machine.uc.UcError as error:
        raise ProbeError(f"specialist execution failed at {machine.reg('eip'):#x}: {error}") from error
    finally:
        cpu.ctl_exits_enabled(False)
    pc = machine.reg("eip")
    if machine.failure or pc not in stops:
        raise ProbeError(machine.failure or "original did not reach the specialist checkpoint")
    return pc


def probe(oracle, data):
    initial, mutable = fixture(data)
    machine = Blocks(oracle.image, [f[1:] for f in FUNCTIONS], initial, mutable)
    sp = energy.STACK + 508
    machine.run(BEST[1], RETURN, {"esp": sp})
    best = NAMES[machine.reg("eax")]
    if machine.reg("esp") != sp + 4:
        raise ProbeError("best_specialist returned with an unexpected stack")
    # Inspect the gate for each table row. The original dialog uses 999 when
    # editing an ordinary worker, and the saved job for an existing specialist.
    edited = data["edited_slot"]
    if edited is None:
        selected = 999
    elif edited < 16:
        selected = NAMES.index(data["jobs"][edited])
    else:
        selected = NAMES.index(best)
    frame = energy.STACK + 320
    cpu = machine.cpu
    regs = machine.registers
    cpu.mem_write(frame - 0x10, energy.word(selected))
    offered = []
    for i, name in enumerate(NAMES):
        cpu.reg_write(regs.UC_X86_REG_EBP, frame)
        cpu.reg_write(regs.UC_X86_REG_ESP, energy.STACK + 160)
        cpu.reg_write(regs.UC_X86_REG_EBX, CITIZENS + i * ROW_SIZE + 12)
        cpu.mem_write(frame - 0x18, energy.word(i))
        if checkpoint(machine, CHOOSER[1], (SHOW_ROW, SKIP_ROW)) == SHOW_ROW:
            offered.append(name)

    cpu.reg_write(regs.UC_X86_REG_ESP, sp)
    # Large overflow rosters repeatedly call the original default-role selector.
    checkpoint(machine, energy.ENTRY, (AFTER_SPECIALISTS,), instruction_limit=150_000)
    income = {name: machine.i32(energy.BASE + offset) for name, offset in energy.TOTALS.items()}
    packed = machine.read(energy.BASE + 132, 8)
    assigned = [NAMES[(packed[i // 2] >> (4 * (i % 2))) & 15] for i in range(len(data["jobs"]))]
    machine.run(AFTER_SPECIALISTS, RETURN)
    if machine.reg("esp") != sp + 4:
        raise ProbeError("base_energy returned with an unexpected stack")
    rows = [{key: machine.i32(address + i * 4) for key, address in garrison.ROWS.items()}
            for i in range(5)]
    final = {key: machine.i32(energy.BASE + 280 + 4 * i) for i, key in enumerate(garrison.ROWS)}
    qualifies = checkpoint(machine, GOLDEN_AGE[1], (QUALIFIES, ORDINARY)) == QUALIFIES
    return {"offered_jobs": offered, "best_job": best, "assigned_jobs": assigned,
            "specialist_income": income, "psych_rows": rows, "final_mood": final,
            "qualifies_for_golden_age": qualifies}


if __name__ == "__main__":
    sys.exit(run_contract(__file__, ALGORITHM, validate_input, probe, FUNCTIONS, DEPENDENCIES))
