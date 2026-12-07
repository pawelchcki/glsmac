"""Fresh reference CPU with named observation boundaries inside a native function."""

import struct

from economy.blocks import Blocks
from original import IMAGE_BASE, ProbeError, STACK_BASE

FRAME = STACK_BASE + 0xC00
SP = FRAME - 0x200
SENTINEL = STACK_BASE + 0xFF0
VEHICLES = 0x952828
DESIGNS = 0x9AB868
CHASSIS = 0x94A379
TILES = 0x03000000
STRIDE = 52
CLAMP = ("bounded integer helper", 0x422F00, 0x422F1E)


def word(value):
    return struct.pack("<I", value & 0xFFFFFFFF)


def table(image, addr, size):
    offset = addr - IMAGE_BASE
    if not 0 <= offset <= len(image) - size:
        raise ProbeError("table outside the verified PE image")
    return addr, image[offset:offset + size]


class Checkpoints(Blocks):
    def __init__(self, oracle, functions, data, mutable=(), locals_=(), arguments=()):
        stack = bytearray(4096)
        for offset, value in locals_:
            struct.pack_into("<I", stack, FRAME - STACK_BASE + offset, value & 0xFFFFFFFF)
        for index, value in enumerate((SENTINEL, *arguments)):
            struct.pack_into("<I", stack, SP - STACK_BASE + 4 * index, value & 0xFFFFFFFF)
        self.stops = set()
        self.watch = {}
        super().__init__(oracle.image, [f[1:] for f in functions],
                         [*data, (STACK_BASE, stack)], [*mutable, (STACK_BASE, STACK_BASE + len(stack))])
        self.cpu.reg_write(self.registers.UC_X86_REG_EBP, FRAME)
        self.cpu.reg_write(self.registers.UC_X86_REG_ESP, SP)

    def _instruction(self, cpu, address, size, data):
        if address in self.stops:
            cpu.emu_stop()
            return
        super()._instruction(cpu, address, size, data)
        if address in self.watch and not self.failure:
            self.watch[address]()

    def until(self, entry, stops, registers=None):
        """Return the address actually reached before executing its instruction."""
        self.stops = set(stops)
        for name, value in (registers or {}).items():
            register = getattr(self.registers, "UC_X86_REG_" + name.upper())
            self.cpu.reg_write(register, value & 0xFFFFFFFF)
        try:
            self.cpu.emu_start(entry, SENTINEL, timeout=2_000_000, count=150_000)
        except self.uc.UcError as error:
            raise ProbeError(self.failure or f"original fault at {self.reg('eip'):#x}: {error}") from error
        dest = self.reg("eip")
        if self.failure or dest not in self.stops:
            raise ProbeError(self.failure or f"missed original checkpoint at {dest:#x}")
        return dest

    def frame(self, offset):
        return self.i32(FRAME + offset)

    def args(self, count):
        return [self.i32(self.reg("esp") + 4*i) for i in range(count)]

    def u8(self, addr):
        return self.read(addr, 1)[0]


def map_data(width, height, tiles, wrap=False):
    if len(tiles) != width // 2 * height * 44:
        raise ProbeError("tile fixture size disagrees with dimensions")
    return [(0x949870, word(width)), (0x949874, word(height)), (0x68FAF0, word(width // 2)),
            (0x94988C, word(int(not wrap))), (0x94A30C, word(TILES)), (TILES, tiles)]
