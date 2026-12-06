"""Follow Classic defender selection through post-battle survivor recovery."""

from importlib.metadata import version
from pathlib import Path
import struct

from chained_scenarios import combat_chain_original as contract
from classic_smac import combat as layout, runtime
from classic_smac_combat import (air_battle, checkpoints, crt, defender_original as defender,
                                promotion_original as promotion, resolution_elimination as elimination,
                                strength_original as strength)
from classic_smac_combat.checkpoints import Checkpoints, FRAME, STRIDE, VEHICLES, word
from classic_smac_deep import artillery
from combat.trace_runner import source_hash
from original import ProbeError
from protocol import ProtocolError

ALGORITHM = contract.ALGORITHM
STAGES = contract.STAGES
WEIGHTS = ("battle_fight_2 post-strength hit points and damage weights", 0x51AF40, 0x51B0AB)
FUNCTIONS = tuple(dict.fromkeys((*defender.FUNCTIONS, WEIGHTS, *air_battle.FUNCTIONS[1:8],
                                *elimination.FUNCTIONS, *promotion.FUNCTIONS)))


def fixture(image, v):
    order = [2, 1] if v["reverse"] else [1, 2]
    profile = dict(attacker=air_battle.unit(v["attacker"], v["morale"], 0),
                   stack=[air_battle.unit(v["defenders"][0], 3, v["first_damage"]),
                          air_battle.unit(v["defenders"][1], 2, 0)],
                   chain=order, start=order[0], site=v["site"], prefer_artillery=False)
    initial, mutable = defender.fixture(image, profile)
    data = dict(initial)
    del data[defender.STACK], data[defender.RETURN]
    mutable = [r for r in mutable if r[0] != defender.STACK]
    vehicles = b"".join(data.pop(VEHICLES + i * STRIDE) for i in range(3))
    writable = {VEHICLES: vehicles, elimination.COUNT: word(3), elimination.COUNTERS: bytes(12),
                **{addr: word(-1) for addr in (*elimination.SELECTIONS, *promotion.LIFT)}}
    # Output buffers used while formatting the survivor's morale name.
    for address, size in ((0x8CF288, 4), (0x9C397C, 4), (0x9C39CC, 4),
                          (0x9C39F4, 256), (0x9C0B88, 256)):
        writable[address] = bytes(size)
    data.update({0x9430D4: word(7), 0x959FF0: word(0), 0x959FDC: word(100),
                 0x949308: word(0), 0x9C4400: word(0),
                 0x6C73AC: bytes(1), 0x7F0B54: bytes(32), **dict(crt.fixture(v["seed"]))})
    # Combat modifiers and rank names share the original's text lookup pool.
    data.update(strength.LABEL_FIXTURE)
    morale = dict(promotion.label_fixture())
    rank_names = morale.pop(0x03011000)
    pool = data[artillery.LABEL_POOL]
    data[artillery.LABEL_POOL] += rank_names
    rank_pointers = [artillery.LABEL_POOL + len(pool) + i * 16 for i in range(7) for _ in range(2)]
    morale[0x96E3F8] = struct.pack("<14I", *rank_pointers)
    del morale[0x9C159C], morale[0x9C15A4]
    data.update(morale)
    data[0x9C15A4] = word(len(data[artillery.LABEL_POOL]))
    for addr, value in strength.RULES.items():
        struct.pack_into("<i", data[0x9BA428], addr - 0x9BA428, value)
    for faction in (1, 2):
        offset = layout.FACTION_STRIDE * faction
        active = bytearray(64)
        for slot in ((0,) if faction == 1 else (1, 2)):
            active[32 + slot] = 1
        writable.update({elimination.ACTIVE + offset: active, elimination.LOSSES + offset: bytes(128),
                         elimination.COMBAT_TOTAL + offset: word(sum(active))})
    for faction in range(1, 8):
        data[0x95F050 + layout.FACTION_STRIDE * faction] = b"\xff" * 400
    data.update(writable)
    mutable += [(addr, addr + len(buf)) for addr, buf in writable.items()] + list(crt.MUTABLE)
    tiles = data[layout.MAP_FIXTURE]
    for xy in (defender.SOURCE, defender.TARGET):
        addr = tile_address(xy)
        offset = addr - layout.MAP_FIXTURE
        items, = struct.unpack_from("<I", tiles, offset + 8)
        struct.pack_into("<I", tiles, offset + 8, items | 0x2000)
        mutable.extend(((addr + 2, addr + 3), (addr + 8, addr + 12), (addr + 16, addr + 24)))
    return data, mutable, order[0]


def tile_address(xy):
    x, y = xy
    return layout.MAP_FIXTURE + 44 * (4 * y + x // 2)


def roster(cpu):
    count = cpu.i32(elimination.COUNT)
    if not 1 <= count <= 3:
        raise ProbeError("invalid native roster count")
    rows = []
    for slot in range(count):
        raw = cpu.read(VEHICLES + slot * STRIDE, STRIDE)
        rows.append(dict(design=struct.unpack_from("<h", raw, 10)[0], owner=raw[14],
                         xy=list(struct.unpack_from("<hh", raw)), damage=raw[16], morale=raw[36],
                         movement_spent=raw[40], state=struct.unpack_from("<I", raw, 4)[0],
                         links=list(struct.unpack_from("<hh", raw, 48))))
    return rows


def tile_items(cpu):
    return [cpu.i32(tile_address(xy) + 8) for xy in (defender.SOURCE, defender.TARGET)]


def modifiers(cpu, side):
    count = cpu.i32(artillery.BATTLE_STATE + side * 4)
    if not 0 <= count <= 4:
        raise ProbeError("invalid modifier count")
    entries = []
    for index in range(side * 4, side * 4 + count):
        label, nul, _ = cpu.read(artillery.DISPLAY_TEXT + 80 * index, 80).partition(b"\0")
        if not nul or label.decode("ascii") not in strength.LABEL_POINTERS.values():
            raise ProbeError("unexpected tactical modifier label")
        entries.append(dict(label=label.decode("ascii"), percent=cpu.i32(artillery.DISPLAY_PERCENT + 4 * index)))
    return entries


def observe(oracle, _algorithm, values):
    data, mutable, start = fixture(oracle.image, values)
    cpu = Checkpoints(oracle, FUNCTIONS, data.items(), mutable)
    crt.install(cpu)
    promotion.install_char_lower(cpu)
    visits = []

    def candidate():
        visits.append(dict(slot=cpu.reg("esi"), strengths=None, score=None, leader=None))

    def strengths_returned():
        sp = cpu.reg("esp")
        visits[-1]["strengths"] = [cpu.i32(sp + 0x48), cpu.i32(sp + 0x30)]

    def compare_score():
        visits[-1]["score"], = struct.unpack("<i", word(cpu.reg("esi")))

    def leader():
        visits[-1]["leader"] = cpu.i32(cpu.reg("esp") + 0x18)

    cpu.watch.update({defender.VISIT: candidate, defender.STRENGTH_RETURN: strengths_returned,
                      defender.SCORE_COMPARE: compare_score, defender.SELECTION: leader})
    selected = promotion.call(cpu, defender.BEST, (start, 0, 0))
    if selected not in (1, 2):
        raise ProbeError("selected slot is outside the defending stack")
    steps = []

    def mark(step, **values):
        steps.append({"step": step, **values})

    mark("selection", visited=visits, selected=selected, roster=roster(cpu), tile_items=tile_items(cpu))
    promotion.call(cpu, artillery.BATTLE, (0, selected, FRAME + 0x18, FRAME + 0x28, 0))
    mark("strength", raw=[cpu.frame(0x18), cpu.frame(0x28)],
         effective_morale=[cpu.i32(layout.COMBAT_MORALE + 4 * i) for i in (0, 1)],
         attacker_modifiers=modifiers(cpu, 0), defender_modifiers=modifiers(cpu, 1))
    # The caller has five outgoing arguments still on the stack at WEIGHTS.
    # Headless mode, disabled retreat and vehicle offsets are its live controls.
    for offset, value in ((0x20, 0), (0x1C, selected * STRIDE), (0x30, 0), (0x48, 0), (0x15C, 0)):
        cpu.cpu.mem_write(FRAME + offset, word(value))
    cpu.until(WEIGHTS[1], {WEIGHTS[2]}, {"esp": FRAME - 20, "ebp": 0, "edi": selected * STRIDE})
    mark("weights", hit_points=[cpu.frame(0x64), cpu.frame(0x68)],
         damage_weights=[cpu.frame(0x8C), cpu.frame(0x40)])
    rounds = []
    casualty = None

    def damaged(slot):
        nonlocal casualty
        casualty = slot
        rounds.append([cpu.u8(VEHICLES + i * STRIDE + 16) for i in (0, selected)])

    cpu.watch[0x51D3E2] = lambda: damaged(selected)
    cpu.watch[0x51D7BE] = lambda: damaged(0)
    cpu.until(0x51D2BE, {0x51D949})
    if casualty is None:
        raise ProbeError("original round loop ended before any damage write")
    winner = selected if casualty == 0 else 0
    mark("rounds", damage=rounds, casualty=casualty, seed=cpu.i32(crt.SEED) & 0xFFFFFFFF)
    promotion.call(cpu, promotion.PROMOTE, (winner,))
    before = roster(cpu)
    mark("promotion", survivor=winner, roster=before, seed=cpu.i32(crt.SEED) & 0xFFFFFFFF)
    counters = elimination.COUNTERS
    promotion.call(cpu, elimination.KILL, (casualty, counters, counters + 4, counters + 8, winner, 1))
    after = roster(cpu)
    mark("elimination", roster=after, counters=list(struct.unpack("<3i", cpu.read(counters, 12))),
         tile_items=tile_items(cpu),
         combat_totals=[cpu.i32(elimination.COMBAT_TOTAL + i * layout.FACTION_STRIDE) for i in (1, 2)])
    live, = [i for i, unit in enumerate(after) if unit["design"] == before[winner]["design"]]
    promotion.call(cpu, promotion.MONOLITH, (live,))
    mark("monolith", slot=live, roster=roster(cpu), tile_items=tile_items(cpu),
         seed=cpu.i32(crt.SEED) & 0xFFFFFFFF)
    for slot in range(len(after)):
        level = promotion.call(cpu, promotion.MORALE, (slot, 1, 0))
        mark(f"effective_morale_slot_{slot}", slot=slot, level=level)
    return {"checkpoints": steps}


def validate(algorithm, values):
    if algorithm != ALGORITHM:
        raise ProtocolError("unknown combat chain contract")
    contract.validate(values)


def main():
    root = Path(__file__).resolve().parents[1]
    sources = [Path(m.__file__) for m in (runtime, contract, layout, artillery, air_battle, checkpoints,
                                          crt, defender, promotion, elimination, strength)]
    sources.append(Path(__file__))
    sources.extend(root / path for path in (
        "classic_smac/core.py", "classic_smac_deep/ai_zoc.py", "classic_smac_deep/interception.py",
        "combat_tactical/air_battle.py", "combat_tactical/checkpoints.py", "combat_tactical/defender_original.py",
        "combat_tactical/promotion_original.py", "combat_tactical/strength_original.py",
        "economy/blocks.py", "original.py", "protocol.py",
    ))
    metadata = dict(contract=ALGORITHM, adapter_sha256=source_hash(__file__),
                    runner_sha256=source_hash(runtime.__file__),
                    source_sha256={str(p.relative_to(root)): source_hash(p) for p in sources})

    def record(oracle, algorithm, values):
        # The Classic runner checks the fingerprint before constructing this oracle.
        if "pefile_version" not in metadata:
            metadata["pefile_version"] = version("pefile")
        return observe(oracle, algorithm, values)

    return runtime.run(record, {ALGORITHM: FUNCTIONS}, validate, metadata=metadata)


if __name__ == "__main__":
    raise SystemExit(main())
