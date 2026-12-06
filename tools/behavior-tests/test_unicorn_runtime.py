"""Asset-free runtime tests. The tiny x86 programs here are synthetic ABI fixtures."""

import hashlib
import importlib.util
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import unicorn_runtime as runtime


BASE = 0x400000
CODE = BASE + 0x1000
DATA = BASE + 0x2000


def synthetic_pe(program, *, data=b"data", data_flags=0xC0000040):
    """Two page-aligned sections and a zero-filled virtual data tail."""
    image = bytearray(0x600)
    image[:2] = b"MZ"
    struct.pack_into("<I", image, 0x3C, 0x80)
    image[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", image, 0x84, 0x14C, 2, 0, 0, 0, 224, 0x102)
    opt = 0x98
    struct.pack_into("<H", image, opt, 0x10B)
    struct.pack_into("<III", image, opt + 28, BASE, 0x1000, 0x200)
    struct.pack_into("<II", image, opt + 56, 0x4000, 0x200)
    for index, (name, virtual_size, flags) in enumerate((
        (b".text", 0x200, 0x60000020), (b".data", 0x1400, data_flags),
    )):
        struct.pack_into("<8sIIII12xI", image, opt + 224 + 40 * index,
                         name, virtual_size, 0x1000 * (index + 1), 0x200,
                         0x200 * (index + 1), flags)
    image[0x200:0x200 + len(program)] = program
    image[0x400:0x400 + len(data)] = data
    return bytes(image)


class RuntimeBoundaryTests(unittest.TestCase):
    def test_import_needs_only_standard_library(self):
        subprocess.run([sys.executable, "-I", "-S", "-c",
                        "import sys; sys.path.insert(0,sys.argv[1]); "
                        "import unicorn_runtime; "
                        "assert not {'unicorn','pefile'}.intersection(sys.modules)",
                        str(Path(runtime.__file__).parent)], check=True)

    def test_rejects_unrecognized_or_other_edition_before_import(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "terranx.exe"
            path.write_bytes(b"synthetic content")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            with mock.patch.dict(sys.modules, {"pefile": None, "unicorn": None}):
                with self.assertRaisesRegex(runtime.ProbeError, digest):
                    runtime.UnicornRuntime(path, edition="alien-crossfire")
                with mock.patch.object(runtime, "EXECUTABLE_EDITIONS", {digest: "classic"}):
                    with self.assertRaisesRegex(runtime.ProbeError, "fingerprint identifies classic"):
                        runtime.UnicornRuntime(path, edition="alien-crossfire")
                    with self.assertRaisesRegex(runtime.ProbeError, "requirements-reference"):
                        runtime.UnicornRuntime(path, edition="classic")

    def test_pins_both_observed_editions(self):
        self.assertEqual(runtime.EXECUTABLE_EDITIONS, {
            "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01": "classic",
            "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf": "alien-crossfire",
        })

    def test_words_reject_truncation_and_coercion(self):
        self.assertEqual(runtime._word(-(1 << 31)), 1 << 31)
        self.assertEqual(runtime._word(-1), 0xFFFFFFFF)
        for value in (True, 1.0, "0", 1 << 32, -(1 << 31) - 1):
            with self.subTest(value=value), self.assertRaises(runtime.ProbeError):
                runtime._word(value)

    def test_section_mapping_preserves_permissions_and_virtual_zero_fill(self):
        machine = runtime.UnicornRuntime.__new__(runtime.UnicornRuntime)
        machine._emu = mock.Mock()
        machine._uc = SimpleNamespace(UC_PROT_READ=1, UC_PROT_WRITE=2, UC_PROT_EXEC=4)
        section = SimpleNamespace(VirtualAddress=0x1000, Misc_VirtualSize=0x1500,
                                  SizeOfRawData=4, Characteristics=0xC0000040,
                                  get_data=lambda: b"data")
        pe = SimpleNamespace(FILE_HEADER=SimpleNamespace(Machine=0x14C), sections=[section],
                             OPTIONAL_HEADER=SimpleNamespace(Magic=0x10B, ImageBase=BASE,
                                                             SizeOfHeaders=0x200))
        machine._map_pe(pe, bytes(512))
        self.assertEqual(machine._emu.mem_map.call_args_list,
                         [mock.call(BASE, 0x1000, 1), mock.call(CODE, 0x2000, 3)])
        self.assertEqual(machine._emu.mem_write.call_args_list,
                         [mock.call(BASE, bytes(512)), mock.call(CODE, b"data")])
        pe.FILE_HEADER.Machine = 0x8664
        with self.assertRaisesRegex(runtime.ProbeError, "32-bit x86"):
            machine._map_pe(pe, bytes(512))


@unittest.skipUnless(importlib.util.find_spec("unicorn") and importlib.util.find_spec("pefile"),
                     "requires the optional reference dependencies")
class SyntheticExecutionTests(unittest.TestCase):
    def machine(self, program, **sections):
        content = synthetic_pe(program, **sections)
        digest = hashlib.sha256(content).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.exe"
            path.write_bytes(content)
            with mock.patch.object(runtime, "EXECUTABLE_EDITIONS", {digest: "synthetic"}):
                return runtime.UnicornRuntime(path, edition="synthetic")

    def test_cdecl_stdcall_and_thiscall(self):
        # Return arg1 - arg2; thiscall additionally adds ECX.
        difference = b"\x8b\x44\x24\x04\x2b\x44\x24\x08"
        caller = self.machine(difference + b"\xc3")
        self.assertEqual(caller.cdecl(CODE, -1, 2), 0xFFFFFFFD)
        with self.assertRaisesRegex(runtime.ProbeError, "stack cleanup"):
            caller.stdcall(CODE, 4, 2)
        callee = self.machine(difference + b"\xc2\x08\x00")
        self.assertEqual(callee.stdcall(CODE, 8, 3), 5)
        with self.assertRaisesRegex(runtime.ProbeError, "stack cleanup"):
            callee.cdecl(CODE, 4, 2)
        method = self.machine(difference + b"\x01\xc8\xc2\x08\x00")
        self.assertEqual(method.thiscall(CODE, 0x1000, 8, 3), 0x1005)

    def test_restore_data_cpu_and_stack_after_failure(self):
        # Increment data, change callee-preserved EBX and trap.
        machine = self.machine(b"\xff\x05" + struct.pack("<I", DATA) + b"\x43\xcc")
        self.assertEqual(machine.read(DATA + 0x1000, 4), bytes(4))
        machine.write(DATA, bytes(4))
        machine.snapshot()
        for _ in range(2):
            with self.assertRaisesRegex(runtime.ProbeError, "interrupt"):
                machine.cdecl(CODE, 42)
            self.assertEqual(machine.read(DATA, 4), b"\x01\0\0\0")
            machine.restore()
            self.assertEqual(machine.read(DATA, 4), bytes(4))
            self.assertEqual(machine.read(runtime.STACK_BASE + runtime.STACK_SIZE - 8, 8), bytes(8))
            self.assertEqual(machine._emu.reg_read(machine._regs.UC_X86_REG_EBX), 0)

    def test_restore_writable_code_and_its_translated_blocks(self):
        # The two verified editions each have a writable executable section.
        # Guest code changes a synthetic function's immediate return value.
        patch = b"\xc6\x05" + struct.pack("<I", DATA + 1) + b"\x05\xc3"
        machine = self.machine(patch, data=b"\xb8\x02\0\0\0\xc3", data_flags=0xE0000020)
        with self.assertRaisesRegex(runtime.ProbeError, "fixture write"):
            machine.write(DATA + 1, bytes([10]))
        for _ in range(2):
            self.assertEqual(machine.cdecl(DATA), 2)
            machine.cdecl(CODE)
            self.assertEqual(machine.cdecl(DATA), 5)
            machine.restore()

    def test_bounds_and_returns(self):
        loop = self.machine(b"\xeb\xfe")
        for value in (False, 0, -1, 1 << 32):
            with self.assertRaisesRegex(runtime.ProbeError, "instruction limit"):
                loop.cdecl(CODE, instruction_limit=value)
        with self.assertRaisesRegex(runtime.ProbeError, "instruction/time limit"):
            loop.cdecl(CODE, instruction_limit=5)
        with self.assertRaisesRegex(runtime.ProbeError, "callee-preserved"):
            self.machine(b"\x43\xc3").cdecl(CODE)
        for address in (BASE, DATA, runtime.RETURN_ADDRESS):
            with self.assertRaisesRegex(runtime.ProbeError, "entry"):
                loop.cdecl(address)
        for address in (BASE, CODE, runtime.RETURN_ADDRESS, DATA + 0x1FFF):
            with self.assertRaisesRegex(runtime.ProbeError, "fixture write"):
                loop.write(address, b"ab")

    def test_unmapped_and_protected_access_are_fail_closed(self):
        for program, message in (
            (b"\xa1" + struct.pack("<I", 0x11100000), "unmapped read"),
            (b"\xa3" + struct.pack("<I", 0x11100000), "unmapped write"),
            (b"\xb8" + struct.pack("<I", 0x11100000) + b"\xff\xe0", "unmapped fetch"),
            (b"\xa3" + struct.pack("<I", CODE), "protected write"),
            (b"\xb8" + struct.pack("<I", DATA) + b"\xff\xe0", "protected fetch"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(
                    runtime.ProbeError, message + " at 0x[0-9a-f]{8}, size .*EIP 0x"):
                self.machine(program).cdecl(CODE)

    def test_stub_needs_explicit_fixture_and_observes_arguments(self):
        # Pass ECX=3, push 7, call the trap at CODE+13, then return.
        machine = self.machine(b"\xb9\x03\0\0\0\x6a\x07\xe8\x01\0\0\0\xc3\xcc")
        with self.assertRaisesRegex(runtime.ProbeError, "interrupt"):
            machine.cdecl(CODE)
        machine.restore()
        callback = mock.Mock(return_value=117)
        machine.add_stub(CODE + 13, callback, argument_count=1, callee_pops=True)
        self.assertEqual(machine.cdecl(CODE), 117)
        callback.assert_called_once_with(3, (7,))
        with self.assertRaisesRegex(runtime.ProbeError, "original executable code"):
            machine.cdecl(CODE + 13)
        with self.assertRaisesRegex(runtime.ProbeError, "duplicate stub"):
            machine.add_stub(CODE + 13, callback, argument_count=1, callee_pops=True)


if __name__ == "__main__":
    unittest.main()
