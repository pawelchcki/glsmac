"""Observe the SMAX social_ai recommendation call in a synthetic two-faction world."""

import argparse
import hashlib
from pathlib import Path
import platform
import struct
import sys

from ai_mapgen.runner import fields, integer
from protocol import ProtocolError, load_request, write_response
import unicorn_runtime
from unicorn_runtime import ProbeError, UnicornRuntime

ALGORITHM = "ai.social_policy_recommendation.v1"
SOCIAL_AI = 0x005B4790
COMPARE_SCORE = 0x005B5472
SOCIAL_FIELDS = 0x0094B000
FACTIONS = 0x0096C9E0
FACTION_STRIDE = 0x20CC
FACTION_RULES = 0x00946A50
RULE_STRIDE = 1436
BASES = 0x0097D040
MAP = unicorn_runtime.STACK_BASE
RECOMMENDATION = unicorn_runtime.STACK_BASE + 0x200
PEEK_MESSAGE_IAT = 0x00669358
EMPTY_QUEUE_RETURNS = {0x005FCA70, 0x005FCA87, 0x005FCA9E}

# Fictional policy bonuses, in native social rating units. Each named row
# supplies the non-default models' (rating index, signed change) pairs.
POLICY_RULES = (
    (((2, 2), (5, 1)), ((6, 3), (2, -2)), ((1, 2), (4, -1))),
    (((0, 3), (5, -2)), ((9, 2), (1, -2)), ((7, 3), (6, -1))),
    (((10, 4), (8, -2)), ((9, 2), (0, 1)), ((4, 3), (2, 1))),
    (((5, 3), (9, -1)), ((1, 2), (8, 2)), ((3, 3), (6, 1))),
)
RELATIONS = {"none": 0, "truce": 0x0C, "treaty": 0x0A, "pact": 0x0B, "vendetta": 0x18}


def words(*values):
    return struct.pack(f"<{len(values)}i", *values)


def validate(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported social policy algorithm")
    data = case["input"]
    fields(data, {"slot", "priorities", "fight", "agenda", "opposition", "current",
                  "known_tech_mask", "population", "relation", "rival_mind_control_total", "focus_rating"})
    for key, low, high in (("slot", 1, 7), ("fight", -1, 1), ("agenda", 0, 12),
                           ("opposition", 0, 12), ("known_tech_mask", 0, 4095),
                           ("rival_mind_control_total", 0, 24), ("focus_rating", 0, 10)):
        integer(data[key], low, high, key)
    for key, length, low, high in (("priorities", 4, 0, 1), ("current", 4, 0, 3)):
        vector = data[key]
        if type(vector) is not list or len(vector) != length:
            raise ProtocolError(f"{key} must have {length} entries")
        for value in vector:
            integer(value, low, high, key)
    if type(data["population"]) is not list or not 1 <= len(data["population"]) <= 3:
        raise ProtocolError("population must list one to three base sizes")
    for value in data["population"]:
        integer(value, 1, 32, "population")
    if type(data["relation"]) is not str or data["relation"] not in RELATIONS:
        raise ProtocolError("unknown rival relation")


class SocialOracle:
    def __init__(self, path):
        self.machine = vm = UnicornRuntime(path, edition="alien-crossfire")
        self.scores = []
        # The unbound USER32.PeekMessageA import is invoked only by the
        # original event pump. Reject any other caller reaching this address.
        self.peek_entry, = struct.unpack("<I", vm.read(PEEK_MESSAGE_IAT, 4))
        vm.add_stub(self.peek_entry, self.empty_queue, argument_count=5, callee_pops=True)
        vm._emu.hook_add(vm._uc.UC_HOOK_CODE, self.observe_score,
                         begin=COMPARE_SCORE, end=COMPARE_SCORE)
        vm.write(FACTIONS, bytes(8 * FACTION_STRIDE))
        vm.write(FACTION_RULES, bytes(8 * RULE_STRIDE))
        vm.write(0x009A6514, words(*([-1] * 64)))  # unbuilt projects
        vm.write(0x009A649C, words(0))  # scenario rules
        vm.write(0x009A64C0, words(0))
        vm.write(0x009A64E8, words(0))  # computer slots
        vm.write(0x009BE68C, words(0))  # empty window inventory
        vm.write(0x009BE608, words(0))  # no sound device
        vm.write(0x00949870, words(4, 4))
        vm.write(0x0068FAF0, words(2))
        vm.write(0x0094A30C, words(MAP))
        vm.write(MAP, bytes(8 * 44))
        vm.write(0x0094976C, words(7, 14))  # population limits without Hab facilities
        table = bytearray(4 * 212)
        for category, models in enumerate(POLICY_RULES):
            for model, bonuses in enumerate(models, 1):
                tech = category * 3 + model
                struct.pack_into("<i", table, category * 212 + 4 + 4 * model, tech)
                for rating, change in bonuses:
                    struct.pack_into("<i", table, category * 212 + 36 + 44 * model + 4 * rating, change)
                vm.write(0x0094F37C + tech * 44, words(-1, -1))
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
        frame = emulator.reg_read(vm._regs.UC_X86_REG_EBP)
        combination, = struct.unpack("<i", vm.read(frame - 0x28, 4))
        score = emulator.reg_read(vm._regs.UC_X86_REG_EDX)
        self.scores.append([combination, struct.unpack("<i", struct.pack("<I", score))[0]])

    def probe(self, data):
        vm = self.machine
        vm.restore()
        self.scores = []
        slot = data["slot"]
        rival = 1 if slot != 1 else 2
        offset = slot * FACTION_STRIDE
        other = rival * FACTION_STRIDE
        vm.write(0x009A650C, words(rival, slot))
        vm.write(0x0096C9E4 + offset, words(3, 3))
        vm.write(0x0096C9E4 + other, words(4, 3))
        vm.write(0x0096CD3C + offset, words(12))
        vm.write(0x0096CD3C + other, words(20))
        vm.write(0x0096CC08 + offset, words(*data["current"], *data["current"]))
        vm.write(0x0096CDBC + offset, words(data["fight"], *data["priorities"]))
        rule_offset = slot * RULE_STRIDE
        # Zero is the public no-agenda sentinel. The fixture numbers 1..12
        # enumerate three non-default model slots in each category.
        for key, category_addr, model_addr in (("agenda", 0x946FD4, 0x946FDC),
                                               ("opposition", 0x946FD8, 0x946FE0)):
            code = data[key]
            vm.write(category_addr + rule_offset, words((code - 1) // 3 if code else -1))
            vm.write(model_addr + rule_offset, words(1 + (code - 1) % 3 if code else 0))
        vm.write(0x946FE4 + rule_offset, words(-1, -1))
        for tech in range(1, 13):
            owns = data["known_tech_mask"] & (1 << (tech - 1))
            vm.write(0x009A6670 + tech, bytes([1 << slot if owns else 0]))

        populations = data["population"]
        vm.write(0x009A64CC, words(len(populations) + 1))
        cities = [(slot, size) for size in populations] + [(rival, 6)]
        for index, (owner, size) in enumerate(cities):
            base = bytearray(308)
            x, y = index % 2 * 2 + index // 2, index // 2
            struct.pack_into("<hh", base, 0, x, y)
            base[4], base[6] = owner, size
            vm.write(BASES + 308 * index, bytes(base))
            tile = bytearray(44)
            tile[0], tile[2], tile[3] = 0x60, owner, 1
            struct.pack_into("<I", tile, 8, 1)
            vm.write(MAP + (y * 2 + x // 2) * 44, bytes(tile))
        vm.write(0x0096DA3C + offset, words(len(populations)))
        vm.write(0x0096DA48 + offset, words(sum(populations)))
        vm.write(0x0096DA3C + other, words(1))
        vm.write(0x0096DB5C + other + 1, bytes([1]))
        vm.write(0x0096DA48 + other, words(6))
        vm.write(0x0096C9F8 + offset + rival * 4, words(RELATIONS[data["relation"]]))
        vm.write(0x0096C9F8 + other + slot * 4, words(RELATIONS[data["relation"]]))
        vm.write(0x0096DB5C + offset + 1, bytes([len(populations)]))
        vm.write(0x0096DA5C + offset + 2, struct.pack("<H", 4))
        # Fixed, synthetic upkeep statistics, in support minerals, psych and
        # energy loss. They are inputs usually accumulated on earlier turns.
        vm.write(0x0096D070 + offset, words(12, 10, 8, 6, 4, 2, 1, 0))
        vm.write(0x0096D090 + offset, words(*(max(0, 9 - i - j) for i in range(8) for j in range(9))))
        vm.write(0x0096D1B0 + offset, words(0, 1, 2, 4, 6, 8, 11, 14, 17))
        vm.write(0x0096D1DC + offset, words(6, 3, 12))
        vm.write(0x0096CBBC + other, words(data["rival_mind_control_total"]))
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
    sources = (Path(__file__), Path(unicorn_runtime.__file__))
    metadata = dict(
        name="smacx-original-social-ai", kind="original-executable", adapter_version=1,
        executable_sha256=oracle.machine.executable_sha256, engine="unicorn",
        engine_version=oracle.machine._uc.__version__, pefile_version=pefile.__version__,
        python_version=platform.python_version(), function="social_ai", address=f"0x{SOCIAL_AI:08X}",
        windows_fixture="USER32.PeekMessageA returns an empty queue",
        source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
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
