"""Run bounded 32-bit function calls against the two pinned original PE images.

Construct UnicornRuntime(path, edition="alien-crossfire" or "classic") with
the edition for which the probe's addresses were verified. Initialize globals
with write(), then snapshot() once. Before each independent case, restore(),
apply its inputs, call the original, and read() its measured outputs. Multiple
calls within a case share memory. Windows services and game initialization
must be supplied by the contract if needed. No stubs are installed by default.
"""

import hashlib
from pathlib import Path
import struct
from types import MappingProxyType


EXECUTABLE_EDITIONS = MappingProxyType({
    "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf": "alien-crossfire",
    "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01": "classic",
})
PAGE_SIZE = 0x1000
STACK_BASE = 0x1000000
STACK_SIZE = 0x10000
RETURN_ADDRESS = 0x2000000
DEFAULT_INSTRUCTION_LIMIT = 100_000


class ProbeError(ValueError):
    """The requested original call or fixture could not be verified."""


def _word(value):
    if type(value) is not int or not -(1 << 31) <= value < 1 << 32:
        raise ProbeError("expected a signed or unsigned 32-bit integer")
    return value & 0xFFFFFFFF


def _page_size(size):
    return (size + PAGE_SIZE - 1) & -PAGE_SIZE


class UnicornRuntime:
    def __init__(self, path, *, edition):
        executable = Path(path).read_bytes()
        self.executable_sha256 = hashlib.sha256(executable).hexdigest()
        self.edition = EXECUTABLE_EDITIONS.get(self.executable_sha256)
        if self.edition is None:
            raise ProbeError(f"unsupported executable SHA-256: {self.executable_sha256}")
        if self.edition != edition:
            raise ProbeError(f"expected edition {edition!r}, fingerprint identifies {self.edition}")

        try:
            import pefile
            import unicorn
            from unicorn import x86_const
        except ImportError as error:
            raise ProbeError("install the dependencies in requirements-reference.txt") from error

        self._uc = unicorn
        self._regs = x86_const
        self._emu = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
        try:
            with pefile.PE(data=executable, fast_load=True) as pe:
                self._map_pe(pe, executable)
        except (pefile.PEFormatError, unicorn.UcError) as error:
            raise ProbeError(f"cannot map verified executable: {error}") from error

        self._emu.mem_map(STACK_BASE, STACK_SIZE, unicorn.UC_PROT_READ | unicorn.UC_PROT_WRITE)
        # emu_start stops exactly at this address. An access to the page
        # through a different address cannot execute synthetic instructions.
        self._emu.mem_map(RETURN_ADDRESS, PAGE_SIZE, unicorn.UC_PROT_READ)
        self._regions = tuple(self._emu.mem_regions())  # inclusive high addresses
        self._stubs = set()
        self._error = None
        self._emu.hook_add(unicorn.UC_HOOK_MEM_INVALID, self._invalid_access)
        self._emu.hook_add(unicorn.UC_HOOK_INTR, self._interrupt)
        self._emu.reg_write(x86_const.UC_X86_REG_EFLAGS, 0x202)
        self.snapshot()

    def _map_pe(self, pe, executable):
        header = pe.OPTIONAL_HEADER
        if pe.FILE_HEADER.Machine != 0x14C or header.Magic != 0x10B:
            raise ProbeError("expected a 32-bit x86 PE image")
        base = header.ImageBase
        self._emu.mem_map(base, _page_size(header.SizeOfHeaders), self._uc.UC_PROT_READ)
        self._emu.mem_write(base, executable[:header.SizeOfHeaders])
        for section in pe.sections:
            address = base + section.VirtualAddress
            size = max(section.Misc_VirtualSize, section.SizeOfRawData)
            if not size:
                continue
            permissions = 0
            for flag, protection in (
                (0x40000000, self._uc.UC_PROT_READ),
                (0x80000000, self._uc.UC_PROT_WRITE),
                (0x20000000, self._uc.UC_PROT_EXEC),
            ):
                if section.Characteristics & flag:
                    permissions |= protection
            self._emu.mem_map(address, _page_size(size), permissions)
            if section.SizeOfRawData:
                self._emu.mem_write(address, section.get_data())

    def _has_access(self, address, size, permission):
        return (type(address) is int and type(size) is int and size > 0 and
                any(start <= address and address + size - 1 <= end and flags & permission
                    for start, end, flags in self._regions))

    def read(self, address, size):
        """Read a fixture field or result contained in one readable region."""
        if not self._has_access(address, size, self._uc.UC_PROT_READ):
            raise ProbeError(f"invalid fixture read at {address!r} of size {size!r}")
        return bytes(self._emu.mem_read(address, size))

    def write(self, address, data):
        """Set a data fixture. The public fixture API cannot patch code."""
        if (not isinstance(data, bytes)
                or not self._has_access(address, len(data), self._uc.UC_PROT_WRITE)
                or self._has_access(address, len(data), self._uc.UC_PROT_EXEC)):
            raise ProbeError(f"invalid fixture write at {address!r}")
        self._emu.mem_write(address, data)

    def snapshot(self):
        """Replace the case baseline with the current CPU, stack and writable PE sections."""
        memory = [(start, bytes(self._emu.mem_read(start, end - start + 1)), flags)
                  for start, end, flags in self._regions if flags & self._uc.UC_PROT_WRITE]
        self._baseline = (self._emu.context_save(), memory)

    def restore(self):
        """Restore the case baseline, including changes made by failed calls."""
        cpu, memory = self._baseline
        for address, data, flags in memory:
            self._emu.mem_write(address, data)
            if flags & self._uc.UC_PROT_EXEC:
                self._emu.ctl_remove_cache(address, address + len(data))
        self._emu.context_restore(cpu)

    def _invalid_access(self, emulator, access, address, size, _value, _data):
        uc = self._uc
        access_names = {
            uc.UC_MEM_READ_UNMAPPED: "unmapped read", uc.UC_MEM_READ_PROT: "protected read",
            uc.UC_MEM_WRITE_UNMAPPED: "unmapped write", uc.UC_MEM_WRITE_PROT: "protected write",
            uc.UC_MEM_FETCH_UNMAPPED: "unmapped fetch", uc.UC_MEM_FETCH_PROT: "protected fetch",
        }
        pc = emulator.reg_read(self._regs.UC_X86_REG_EIP)
        self._error = f"{access_names[access]} at {address:#010x}, size {size}, EIP {pc:#010x}"
        return False

    def _interrupt(self, emulator, number, _data):
        self._error = f"unsupported interrupt {number:#x}"
        emulator.emu_stop()

    def add_stub(self, address, callback, *, argument_count, callee_pops):
        """Intercept one verified external boundary in executable memory.

        callback(ecx, args) receives unsigned words and must return an explicit
        EAX value. Set callee_pops for stdcall/thiscall. Use only declared
        environmental inputs or observed external services. Reset any
        caller-owned callback state separately for each case.
        """
        if (not self._has_access(address, 1, self._uc.UC_PROT_EXEC) or address in self._stubs
                or type(argument_count) is not int or not 0 <= argument_count < STACK_SIZE // 4
                or type(callee_pops) is not bool or not callable(callback)):
            raise ProbeError("invalid or duplicate stub declaration")

        def dispatch(emulator, _address, _size, _data):
            regs = self._regs
            esp = emulator.reg_read(regs.UC_X86_REG_ESP)
            size = 4 * (argument_count + 1)
            if not STACK_BASE <= esp <= STACK_BASE + STACK_SIZE - size:
                raise ProbeError(f"invalid stack at stub {address:#010x}")
            target, *args = struct.unpack(f"<{argument_count + 1}I", self.read(esp, size))
            if not self._has_access(target, 1, self._uc.UC_PROT_EXEC) and target != RETURN_ADDRESS:
                raise ProbeError(f"invalid stub return address {target:#010x}")
            result = _word(callback(emulator.reg_read(regs.UC_X86_REG_ECX), tuple(args)))
            emulator.reg_write(regs.UC_X86_REG_EAX, result)
            emulator.reg_write(regs.UC_X86_REG_ESP, esp + (size if callee_pops else 4))
            emulator.reg_write(regs.UC_X86_REG_EIP, target)

        self._emu.hook_add(self._uc.UC_HOOK_CODE, dispatch, begin=address, end=address)
        # Already translated blocks must be regenerated to invoke this hook.
        self._emu.ctl_flush_tb()
        self._stubs.add(address)

    def cdecl(self, address, *args, instruction_limit=DEFAULT_INSTRUCTION_LIMIT):
        """Return unsigned EAX after a caller-cleanup call."""
        return self._call(address, args, None, False, instruction_limit)

    def stdcall(self, address, *args, instruction_limit=DEFAULT_INSTRUCTION_LIMIT):
        """Return unsigned EAX after a callee-cleanup call."""
        return self._call(address, args, None, True, instruction_limit)

    def thiscall(self, address, this, *args, instruction_limit=DEFAULT_INSTRUCTION_LIMIT):
        """Pass this in ECX, with callee cleanup of the remaining stack words."""
        return self._call(address, args, _word(this), True, instruction_limit)

    def _call(self, address, args, this, callee_pops, instruction_limit):
        if not self._has_access(address, 1, self._uc.UC_PROT_EXEC) or address in self._stubs:
            raise ProbeError(f"entry must be original executable code: {address!r}")
        if type(instruction_limit) is not int or not 1 <= instruction_limit <= 0xFFFFFFFF:
            raise ProbeError("instruction limit must be a positive 32-bit integer")
        frame_size = 4 * (len(args) + 1)
        if frame_size >= STACK_SIZE:
            raise ProbeError("arguments exceed the original call stack")
        esp = STACK_BASE + STACK_SIZE - frame_size
        frame = struct.pack(f"<{len(args) + 1}I", RETURN_ADDRESS, *map(_word, args))
        regs = self._regs
        emu = self._emu
        preserved = (regs.UC_X86_REG_EBX, regs.UC_X86_REG_ESI,
                     regs.UC_X86_REG_EDI, regs.UC_X86_REG_EBP)
        before = tuple(emu.reg_read(reg) for reg in preserved)
        emu.mem_write(esp, frame)
        emu.reg_write(regs.UC_X86_REG_ESP, esp)
        if this is not None:
            emu.reg_write(regs.UC_X86_REG_ECX, this)
        self._error = None
        try:
            emu.emu_start(address, RETURN_ADDRESS, count=instruction_limit, timeout=1_000_000)
        except self._uc.UcError as error:
            raise ProbeError(self._error or f"original execution failed: {error}") from error
        if self._error:
            raise ProbeError(self._error)
        if emu.reg_read(regs.UC_X86_REG_EIP) != RETURN_ADDRESS:
            raise ProbeError("original call did not return before the instruction/time limit")
        if emu.reg_read(regs.UC_X86_REG_ESP) != esp + (frame_size if callee_pops else 4):
            raise ProbeError("original call returned with incorrect stack cleanup")
        if tuple(emu.reg_read(reg) for reg in preserved) != before:
            raise ProbeError("original call changed a callee-preserved register")
        return emu.reg_read(regs.UC_X86_REG_EAX)
