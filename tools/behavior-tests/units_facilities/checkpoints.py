"""Stop a guarded Blocks fixture at its first observed decision."""

from economy.blocks import covers
from original import ProbeError


def run_until_first(machine, start, stops, registers=None, *, instruction_limit=20000):
    """Return the PC reached, leaving original registers and memory intact.

    Every instruction checkpoint must lie in a declared code range.
    """
    stops = frozenset(stops)
    if (not covers(machine.code, start, 1) or not stops or start in stops
            or type(instruction_limit) is not int or not 1 <= instruction_limit <= 100_000):
        raise ProbeError("invalid original checkpoint or instruction budget")
    if any(not covers(machine.code, pc, 1) for pc in stops):
        raise ProbeError("checkpoint outside the original code ranges")

    for name, value in (registers or {}).items():
        register = getattr(machine.registers, "UC_X86_REG_" + name.upper())
        machine.cpu.reg_write(register, value & 0xFFFFFFFF)

    # Record that the hook itself fired: exhausting the budget immediately
    # before a stop must never masquerade as observing its instruction.
    observed = []

    def checkpoint(cpu, address, size, data):
        if address in stops:
            observed.append(address)
            cpu.emu_stop()

    hook = machine.cpu.hook_add(machine.uc.UC_HOOK_CODE, checkpoint)
    try:
        machine.cpu.emu_start(start, 0, timeout=1_000_000, count=instruction_limit)
    except machine.uc.UcError as error:
        raise ProbeError(f"original execution failed at {machine.reg('eip'):#x}: {error}") from error
    finally:
        machine.cpu.hook_del(hook)
    if machine.failure:
        raise ProbeError(machine.failure)
    pc = machine.reg("eip")
    if observed != [pc]:
        raise ProbeError(f"original failed to reach a declared checkpoint: {pc:#x}")
    return pc
