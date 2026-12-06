"""Observe the Classic social_ai recommendation call in a synthetic two-faction world."""

import argparse
import hashlib
from pathlib import Path
import platform
import struct
import sys

from ai_strategy import social_original as shared
from ai_strategy.social_original import ALGORITHM, POLICY_RULES, RELATIONS, validate, words
from classic_smac.core import FACTIONS, FACTION_STRIDE, TECH_OWNERS
from classic_smac.tiles import BASE_TABLE as BASES, BASE_STRIDE, HALF_WIDTH, MAP_POINTER
from protocol import ProtocolError, load_request, write_response
import unicorn_runtime
from unicorn_runtime import ProbeError, UnicornRuntime

SOCIAL_AI = 0x005CBEE0
COMPARE_SCORE = 0x005CCD1C
SOCIAL_FIELDS = 0x0096DED0
FACTION_RULES = 0x0095A4C8
RULE_STRIDE = 1436
MAP = unicorn_runtime.STACK_BASE
RECOMMENDATION = unicorn_runtime.STACK_BASE + 0x200
PEEK_MESSAGE_IAT = 0x0068B340
EMPTY_QUEUE_RETURNS = {0x00615B90, 0x00615BA7, 0x00615BBE}


class SocialOracle:
    def __init__(self, path):
        self.machine = vm = UnicornRuntime(path, edition="classic")
        self.scores = []
        # The unbound USER32.PeekMessageA import is invoked only by the
        # original event pump. Reject any other caller reaching this address.
        self.peek_entry, = struct.unpack("<I", vm.read(PEEK_MESSAGE_IAT, 4))
        # Classic's unbound import points outside the PE. Map an empty external
        # page for callback dispatch. Only the exact import address is callable.
        page_size = unicorn_runtime.PAGE_SIZE
        page = self.peek_entry & -page_size
        vm._emu.mem_map(page, page_size, vm._uc.UC_PROT_READ | vm._uc.UC_PROT_EXEC)
        vm._regions = tuple(vm._emu.mem_regions())

        def check_import(_emu, address, _size, _context):
            if address != self.peek_entry:
                raise ProbeError("unexpected external import address")

        vm._emu.hook_add(vm._uc.UC_HOOK_CODE, check_import, begin=page, end=page + page_size - 1)
        vm.add_stub(self.peek_entry, self.empty_queue, argument_count=5, callee_pops=True)
        vm._emu.hook_add(vm._uc.UC_HOOK_CODE, self.observe_score,
                         begin=COMPARE_SCORE, end=COMPARE_SCORE)
        vm.write(FACTIONS, bytes(8 * FACTION_STRIDE))
        vm.write(FACTION_RULES, bytes(8 * RULE_STRIDE))
        vm.write(0x95A01C, words(*([-1] * 33)))  # unbuilt projects
        vm.write(0x959FA4, words(0))  # scenario rules
        vm.write(0x959FC8, words(0))
        vm.write(0x959FF0, words(0))  # computer slots
        vm.write(0x9C6B8C, words(0))  # empty window inventory
        vm.write(0x9C6B08, words(0))  # no sound device
        vm.write(0x9B8AF8, words(4, 4))
        vm.write(HALF_WIDTH, words(2))
        vm.write(MAP_POINTER, words(MAP))
        vm.write(MAP, bytes(8 * 44))
        vm.write(0x9BA45C, words(7, 14))  # population limits without Hab facilities
        table = bytearray(4 * 212)
        for category, models in enumerate(POLICY_RULES):
            for model, bonuses in enumerate(models, 1):
                tech = category * 3 + model
                struct.pack_into("<i", table, category * 212 + 4 + 4 * model, tech)
                for rating, change in bonuses:
                    struct.pack_into("<i", table, category * 212 + 36 + 44 * model + 4 * rating, change)
                vm.write(0x9B7BCC + tech * 44, words(-1, -1))
        vm.write(SOCIAL_FIELDS, bytes(table))
        vm.snapshot()

    def empty_queue(self, _this, args):
        vm = self.machine
        esp = vm._emu.reg_read(vm._regs.UC_X86_REG_ESP)
        caller, = struct.unpack("<I", vm.read(esp, 4))
        if caller not in EMPTY_QUEUE_RETURNS or args[1] or args[4]:
            raise ProbeError("unexpected Windows message request")
        return 0

    def observe_score(self, emulator, _address, _size, _context):
        vm = self.machine
        stack = emulator.reg_read(vm._regs.UC_X86_REG_ESP)
        combination, = struct.unpack("<i", vm.read(stack + 0x24, 4))
        score = emulator.reg_read(vm._regs.UC_X86_REG_EAX)
        self.scores.append([combination, struct.unpack("<i", struct.pack("<I", score))[0]])

    def probe(self, data):
        vm = self.machine
        vm.restore()
        self.scores = []
        slot = data["slot"]
        rival = 1 if slot != 1 else 2
        offset = slot * FACTION_STRIDE
        other = rival * FACTION_STRIDE
        vm.write(0x95A014, words(rival, slot))
        vm.write(0x95D1AC + offset, words(3, 3))
        vm.write(0x95D1AC + other, words(4, 3))
        vm.write(0x95D504 + offset, words(12))
        vm.write(0x95D504 + other, words(20))
        vm.write(0x95D3D0 + offset, words(*data["current"], *data["current"]))
        vm.write(0x95D584 + offset, words(data["fight"], *data["priorities"]))
        rule_offset = slot * RULE_STRIDE
        # Zero is the public no-agenda sentinel. The fixture numbers 1..12
        # enumerate three non-default model slots in each category.
        for key, category_addr, model_addr in (("agenda", 0x95AA4C, 0x95AA54),
                                               ("opposition", 0x95AA50, 0x95AA58)):
            code = data[key]
            vm.write(category_addr + rule_offset, words((code - 1) // 3 if code else -1))
            vm.write(model_addr + rule_offset, words(1 + (code - 1) % 3 if code else 0))
        vm.write(0x95AA5C + rule_offset, words(-1, -1))
        for tech in range(1, 13):
            owns = data["known_tech_mask"] & (1 << (tech - 1))
            vm.write(TECH_OWNERS + tech, bytes([1 << slot if owns else 0]))

        populations = data["population"]
        vm.write(0x959FD4, words(len(populations) + 1))
        cities = [(slot, size) for size in populations] + [(rival, 6)]
        for index, (owner, size) in enumerate(cities):
            base = bytearray(BASE_STRIDE)
            x, y = index % 2 * 2 + index // 2, index // 2
            struct.pack_into("<hh", base, 0, x, y)
            base[4], base[6] = owner, size
            vm.write(BASES + BASE_STRIDE * index, bytes(base))
            tile = bytearray(44)
            tile[0], tile[2], tile[3] = 0x60, owner, 1
            struct.pack_into("<I", tile, 8, 1)
            vm.write(MAP + (y * 2 + x // 2) * 44, bytes(tile))
        vm.write(0x95E200 + offset, words(len(populations)))
        vm.write(0x95E20C + offset, words(sum(populations)))
        vm.write(0x95E200 + other, words(1))
        vm.write(0x95E320 + other + 1, bytes([1]))
        vm.write(0x95E20C + other, words(6))
        vm.write(0x95D1C0 + offset + rival * 4, words(RELATIONS[data["relation"]]))
        vm.write(0x95D1C0 + other + slot * 4, words(RELATIONS[data["relation"]]))
        vm.write(0x95E320 + offset + 1, bytes([len(populations)]))
        vm.write(0x95E220 + offset + 2, struct.pack("<H", 4))
        # Fixed, synthetic upkeep statistics, in support minerals, psych and
        # energy loss. They are inputs usually accumulated on earlier turns.
        vm.write(0x95D834 + offset, words(12, 10, 8, 6, 4, 2, 1, 0))
        vm.write(0x95D854 + offset, words(*(max(0, 9 - i - j) for i in range(8) for j in range(9))))
        vm.write(0x95D974 + offset, words(0, 1, 2, 4, 6, 8, 11, 14, 17))
        vm.write(0x95D9A0 + offset, words(6, 3, 12))
        vm.write(0x95D384 + other, words(data["rival_mind_control_total"]))
        vm.write(RECOMMENDATION, words(-1, -1, -1, -1))
        query = [100 + data["focus_rating"], 0, 0, 0] if data["focus_rating"] else data["priorities"]
        vm.cdecl(SOCIAL_AI, slot, *query, RECOMMENDATION, instruction_limit=4_000_000)
        models = struct.unpack("<4i", vm.read(RECOMMENDATION, 16))
        if not self.scores or any(not 0 <= model <= 3 for model in models):
            raise ProbeError("no complete original policy recommendation")
        return {"recommended": list(models), "scores": self.scores}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        validate(case)
    oracle = SocialOracle(args.exe)
    import pefile
    root = Path(__file__).resolve().parents[1]
    sources = (Path(__file__), Path(unicorn_runtime.__file__), Path(shared.__file__))
    metadata = dict(
        name="smac-gog-classic", kind="original-executable", adapter_version=1,
        executable_sha256=oracle.machine.executable_sha256, engine="unicorn",
        engine_version=oracle.machine._uc.__version__, pefile_version=pefile.__version__,
        python_version=platform.python_version(), function="social_ai", address=f"0x{SOCIAL_AI:08X}",
        windows_fixture="USER32.PeekMessageA returns an empty queue",
        source_sha256={str(p.resolve().relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
    )
    results = []
    for case in cases:
        try:
            output = oracle.probe(case["input"])
        except ProbeError as error:
            raise ProbeError(f"{case['id']}: {error}") from error
        results.append(dict(id=case["id"], status="ok", output=output))
    write_response(metadata, results)


if __name__ == "__main__":
    try:
        main()
    except (ProtocolError, ProbeError, OSError) as exc:
        sys.exit(f"original social adapter: {exc}")
