"""Fingerprint-gated PE runner with bounded observation points inside base updates."""

import argparse
import hashlib
from importlib.metadata import version
from pathlib import Path
import struct
import sys

from protocol import ProtocolError, load_request, write_response
import unicorn_runtime
from unicorn_runtime import ProbeError, RETURN_ADDRESS, STACK_BASE, STACK_SIZE, UnicornRuntime


BASE = 0x97D040
BASE_STRIDE = 308
CURRENT_BASE = 0x90EA30
CURRENT_SLOT = 0x689370
FACILITIES = 0x8C
FACTION_STRIDE = 0x20CC
FRAME = STACK_BASE + STACK_SIZE - 256


class BaseRuntime(UnicornRuntime):
    def write_int(self, address, value):
        self.write(address, struct.pack("<i", value))

    def read_int(self, address):
        return struct.unpack("<i", self.read(address, 4))[0]

    def segment(self, entry, stops, *, registers=None, instruction_limit=100_000):
        """Start with an isolated stack frame. Stop *before* one specified instruction."""
        emu, regs = self._emu, self._regs
        stack = FRAME - 256
        emu.reg_write(regs.UC_X86_REG_EBP, FRAME)
        emu.reg_write(regs.UC_X86_REG_ESP, stack)
        self.write_int(stack, RETURN_ADDRESS)
        for reg, value in (registers or {}).items():
            emu.reg_write(getattr(regs, "UC_X86_REG_" + reg), value)
        self._error = None
        emu.ctl_exits_enabled(True)
        try:
            emu.ctl_set_exits(stops)
            # A prior full call may already have translated a block across a
            # new stop point. Retranslate with the active observation points.
            emu.ctl_flush_tb()
            emu.emu_start(entry, 0, timeout=1_000_000, count=instruction_limit)
        except self._uc.UcError as error:
            raise ProbeError(self._error or str(error)) from error
        finally:
            emu.ctl_exits_enabled(False)
            emu.ctl_flush_tb()
        pc = emu.reg_read(regs.UC_X86_REG_EIP)
        if self._error or pc not in stops:
            raise ProbeError(self._error or f"missed observation point, stopped at {pc:#x}")
        return pc


def set_base(rt, slot, owner, population):
    address = BASE + slot * BASE_STRIDE
    rt.write(address, bytes(BASE_STRIDE))
    rt.write(address + 4, bytes((owner, owner, population)))
    rt.write_int(CURRENT_BASE, address)
    rt.write_int(CURRENT_SLOT, slot)
    return address


def set_facilities(rt, base, *ids):
    bits = sum(1 << item for item in ids)
    rt.write(base + FACILITIES, bits.to_bytes(12, "little"))


def run(source, algorithm, validate_case, observe, initialize=None):
    parser = argparse.ArgumentParser(description=algorithm)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    try:
        cases = load_request()["cases"]
        for case in cases:
            validate_case(case)
        rt = BaseRuntime(args.exe, edition="alien-crossfire")
        if initialize:
            initialize(rt)
        rt.snapshot()
        results = []
        for case in cases:
            rt.restore()
            try:
                output = observe(rt, case["input"])
            except ProbeError as error:
                raise ProbeError(f"{case['id']}: {error}") from error
            results.append(dict(id=case["id"], status="ok", output=output))

        def digest(path):
            return hashlib.sha256(Path(path).read_bytes()).hexdigest()

        write_response(dict(
            kind="original-executable", name="GOG Alien Crossfire 2.0 terranx.exe",
            executable_sha256=rt.executable_sha256, contract=algorithm, adapter_version=1,
            engine="unicorn", engine_version=version("unicorn"), pefile_version=version("pefile"),
            adapter_sha256=digest(source), runner_sha256=digest(__file__),
            runtime_sha256=digest(unicorn_runtime.__file__),
        ), results)
    except (OSError, ProtocolError, ProbeError) as error:
        print(f"{algorithm}: {error}", file=sys.stderr)
        return 1
    return 0
