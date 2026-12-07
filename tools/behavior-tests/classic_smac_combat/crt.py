"""One initialized Win32 thread for the Classic executable's CRT random stream."""

import struct


FUNCTIONS = (
    ("CRT rand", 0x00660A8D, 0x00660AAF),
    ("CRT current thread data (initialized thread)", 0x00665681, 0x0066569D),
    ("CRT restore last error and return thread data", 0x006656DC, 0x006656E8),
)
THREAD_DATA = 0x03010000
SEED = THREAD_DATA + 0x14
MUTABLE = ((SEED, SEED + 4),)
TLS_INDEX_ADDRESS = 0x006C5620
TLS_INDEX = 3


def fixture(seed):
    if type(seed) is not int or not 0 <= seed <= 0xFFFFFFFF:
        raise ValueError("the CRT seed must be an unsigned 32-bit integer")
    return [(TLS_INDEX_ADDRESS, struct.pack("<I", TLS_INDEX)), (SEED, struct.pack("<I", seed))]


def install(blocks):
    """Provide the three imported kernel32 calls at the CRT's verified call sites.

    Each hook resumes at the import's return address with the stdcall arguments
    removed. The executable performs the CRT lookup, seed update and draw.
    """
    last_error = 0
    regs = blocks.registers

    def kernel32(cpu, address, size, _data):
        nonlocal last_error
        if address == 0x00665683:  # GetLastError()
            cpu.reg_write(regs.UC_X86_REG_EAX, last_error)
        else:
            esp = blocks.reg("esp")
            argument, = struct.unpack("<I", blocks.read(esp, 4))
            if address == 0x00665691:  # TlsGetValue(index)
                if argument != TLS_INDEX:
                    blocks._stop("original CRT requested an uninitialized TLS index")
                    return
                cpu.reg_write(regs.UC_X86_REG_EAX, THREAD_DATA)
                last_error = 0
            else:  # SetLastError(saved)
                last_error = argument
            cpu.reg_write(regs.UC_X86_REG_ESP, esp + 4)
        cpu.reg_write(regs.UC_X86_REG_EIP, address + size)

    for site in (0x00665683, 0x00665691, 0x006656DD):
        blocks.cpu.hook_add(blocks.uc.UC_HOOK_CODE, kernel32, begin=site, end=site)
