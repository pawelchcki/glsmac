"""Run verified original instruction ranges between explicit observation points."""

import struct

from original import IMAGE_BASE, PAGE_SIZE, ProbeError


def covers(ranges, address, size):
    return any(lo <= address and address + size <= hi for lo, hi in ranges)


class Blocks:
    """One fresh emulator per fixture. Only named data and code are accessible."""

    def __init__(self, image, code, fixture, mutable=()):
        try:
            import unicorn
            from unicorn import x86_const
        except ImportError as error:
            raise ProbeError("install the optional reference dependencies") from error

        self.uc = unicorn
        self.registers = x86_const
        self.cpu = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
        self.code = tuple(code)
        fixture = tuple(fixture)
        self.data = tuple((start, start + len(value)) for start, value in fixture)
        self.mutable = tuple(mutable)
        self.failure = None

        for lo, hi in self.code:
            if not IMAGE_BASE <= lo < hi <= IMAGE_BASE + len(image):
                raise ProbeError("original code range outside the verified PE image")
        for lo, hi in self.data:
            if not 0 <= lo < hi <= 2**32 or any(a < hi and lo < b for a, b in self.code):
                raise ProbeError("invalid fixture range or overlap with original instructions")
        for lo, hi in self.mutable:
            if hi <= lo or not covers(self.data, lo, hi - lo):
                raise ProbeError("writable range must have explicit initial contents")

        pages = {}
        for ranges, permissions in (
            (self.data, unicorn.UC_PROT_READ),
            (self.code, unicorn.UC_PROT_READ | unicorn.UC_PROT_EXEC),
            (self.mutable, unicorn.UC_PROT_WRITE),
        ):
            for lo, hi in ranges:
                for page in range(lo & -PAGE_SIZE, hi, PAGE_SIZE):
                    pages[page] = pages.get(page, 0) | permissions
        for page, permissions in pages.items():
            if permissions & unicorn.UC_PROT_EXEC and permissions & unicorn.UC_PROT_WRITE:
                raise ProbeError("writable fixture shares an original instruction page")
            self.cpu.mem_map(page, PAGE_SIZE, permissions)
        for lo, hi in self.code:
            self.cpu.mem_write(lo, image[lo - IMAGE_BASE:hi - IMAGE_BASE])
        for start, value in fixture:
            self.cpu.mem_write(start, bytes(value))

        self.cpu.hook_add(unicorn.UC_HOOK_CODE, self._instruction)
        self.cpu.hook_add(unicorn.UC_HOOK_MEM_READ, self._read)
        self.cpu.hook_add(unicorn.UC_HOOK_MEM_WRITE, self._write)
        self.cpu.hook_add(unicorn.UC_HOOK_INTR, self._interrupt)
        self.cpu.reg_write(x86_const.UC_X86_REG_EFLAGS, 0x202)

    def _stop(self, reason):
        self.failure = reason
        self.cpu.emu_stop()

    def _instruction(self, cpu, address, size, data):
        if not covers(self.code, address, size):
            self._stop(f"execution left the verified code at {address:#x}")

    def _read(self, cpu, access, address, size, value, data):
        if not covers(self.data, address, size):
            self._stop(f"read outside the fixture at {address:#x}")

    def _write(self, cpu, access, address, size, value, data):
        if not covers(self.mutable, address, size):
            self._stop(f"write outside the mutable fixture at {address:#x}")

    def _interrupt(self, cpu, number, data):
        self._stop(f"unexpected original interrupt {number}")

    def reg(self, name):
        return self.cpu.reg_read(getattr(self.registers, "UC_X86_REG_" + name.upper()))

    def read(self, address, size):
        if size <= 0 or not covers(self.data, address, size):
            raise ProbeError("readback outside the fixture")
        return bytes(self.cpu.mem_read(address, size))

    def i32(self, address):
        return struct.unpack("<i", self.read(address, 4))[0]

    def run(self, start, end, registers=None):
        """Stop before end; preserve machine state across segments of this case."""
        if start == end or not covers(self.code, start, 1):
            raise ProbeError("invalid original block entry")
        for name, value in (registers or {}).items():
            register = getattr(self.registers, "UC_X86_REG_" + name.upper())
            self.cpu.reg_write(register, value & 0xFFFFFFFF)
        try:
            self.cpu.emu_start(start, end, timeout=1_000_000, count=20_000)
        except self.uc.UcError as error:
            raise ProbeError(f"original block failed at {self.reg('eip'):#x}: {error}") from error
        if self.failure:
            raise ProbeError(self.failure)
        if self.reg("eip") != end:
            raise ProbeError(f"original block did not reach its stop address {end:#x}")
