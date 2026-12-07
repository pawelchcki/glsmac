"""One bounded original CPU per defender selection, battle and survivor visit."""

from pathlib import Path
import struct

import combat_original as basic
import protocol
from combat import combat_morale_original, combat_psi_original
from combat import combat_artillery_original as art
from combat_tactical import air_battle, checkpoints, crt, defender_original as defender
from combat_tactical import elimination, promotion_original as promotion, strength_original as strength
from combat_tactical.checkpoints import Checkpoints, FRAME, STRIDE, VEHICLES, table, word
from economy import blocks
from economy.reference_runner import run_contract
from original import FACTION_STRIDE, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "chained_scenarios.combat.v1"
WEIGHTS = ("battle_fight_2 post-strength hit points and damage weights", 0x506EAB, 0x50700D)
FUNCTIONS = tuple(dict.fromkeys((*defender.FUNCTIONS, *strength.FUNCTIONS, WEIGHTS,
                                *air_battle.FUNCTIONS[1:7], *elimination.FUNCTIONS, *promotion.FUNCTIONS)))
ATTACKERS = ("line", "rover", "psi")
PAIRS = (("garrison", "line"), ("jammer", "fusion"), ("trance", "scout"))
SITES = ("land", "bunker", "land_base")
STAGES = ("selection", "strength", "weights", "rounds", "promotion", "elimination", "monolith",
          "effective_morale_slot_0", "effective_morale_slot_1")


def validate(v):
    _fields(v, {"attacker", "defenders", "morale", "first_damage", "site", "reverse", "seed"})
    if v["attacker"] not in ATTACKERS or v["site"] not in SITES:
        raise ProtocolError("unknown attacker or battle site")
    if type(v["defenders"]) is not list or tuple(v["defenders"]) not in PAIRS:
        raise ProtocolError("unsupported defender pair")
    _integer(v["morale"], 0, 6, "attacker morale")
    _integer(v["first_damage"], 0, 9, "first defender damage")
    _integer(v["seed"], 0, 0xffffffff, "seed")
    if type(v["reverse"]) is not bool:
        raise ProtocolError("reverse must be boolean")


def tile_address(xy):
    x, y = xy
    return basic.MAP_FIXTURE + 44 * (4 * y + x // 2)


def fixture(image, v):
    order = [2, 1] if v["reverse"] else [1, 2]
    profile = dict(attacker=air_battle.unit(v["attacker"], v["morale"], 0),
                   stack=[air_battle.unit(v["defenders"][0], 3, v["first_damage"]),
                          air_battle.unit(v["defenders"][1], 2, 0)], chain=order,
                   start=order[0], site=v["site"], prefer_artillery=False)
    initial, mutable = defender.fixture(image, profile)
    data = dict(initial)
    del data[defender.STACK], data[defender.RETURN]
    mutable = [r for r in mutable if r[0] != defender.STACK]
    # The kill routine can compact the final vehicle into any earlier slot.
    vehicles = b"".join(data.pop(VEHICLES + i*STRIDE) for i in range(3))
    writable = {VEHICLES: vehicles, elimination.COUNT: word(3),
                elimination.COUNTERS: bytes(12), **{a: word(-1) for a in elimination.SELECTIONS},
                **{a: word(-1) for a in promotion.LIFT}, 0x9B86A0: bytes(256),
                0x8C6B54: bytes(4), 0x9BB570: bytes(4), 0x9BB5C0: bytes(4), 0x9BB5E8: bytes(256)}
    data.update({0x93F660: word(0), 0x939284: word(7), 0x9A64E8: word(0), 0x9BBFF8: word(0),
                 0x6A76C4: bytes(1), 0x9A64D4: word(100), 0x7D3C3C: bytes(32),
                 **dict(crt.fixture(v["seed"])), **dict([table(image, 0x645A78, 4)])})
    # Merge symbolic battle and unit morale names into the same synthetic string pool.
    data.update(strength.LABEL_FIXTURE)
    morale_names = dict(promotion.label_fixture())
    morale_pool = 0x03011000
    pool = data[art.LABEL_POOL]
    data[art.LABEL_POOL] += morale_names.pop(morale_pool)
    names = [art.LABEL_POOL + len(pool) + i * 16 for i in range(7) for _ in range(2)]
    morale_names[0x952328] = struct.pack("<14I", *names)
    del morale_names[0x9B90DC], morale_names[0x9B90E4]
    data.update(morale_names)
    data[0x9B90E4] = word(len(data[art.LABEL_POOL]))
    for addr, value in strength.RULES.items():
        struct.pack_into("<i", data[0x949738], addr - 0x949738, value)
    for faction in (1, 2):
        offset = FACTION_STRIDE * faction
        active = bytearray(64)
        for i in ((0,) if faction == 1 else (1, 2)):
            active[32+i] = 1
        writable.update({elimination.ACTIVE+offset: active, elimination.LOSSES+offset: bytes(128),
                         elimination.COMBAT_TOTAL+offset: word(sum(active))})
    for faction in range(1, 8):
        data[0x96E88C + FACTION_STRIDE * faction] = b"\xff" * 400
    data.update(writable)
    mutable += [(addr, addr+len(buf)) for addr, buf in writable.items()] + list(crt.MUTABLE)
    tiles = data[basic.MAP_FIXTURE]
    for xy in (defender.SOURCE, defender.TARGET):
        addr = tile_address(xy)
        off = addr - basic.MAP_FIXTURE
        items, = struct.unpack_from("<I", tiles, off+8)
        struct.pack_into("<I", tiles, off+8, items | 0x2000)
        mutable.extend(((addr+2, addr+3), (addr+8, addr+12), (addr+16, addr+20), (addr+20, addr+24)))
    return data, mutable, order[0]


def roster(cpu):
    rows = []
    count = cpu.i32(elimination.COUNT)
    if not 1 <= count <= 3:
        raise ProbeError("invalid native roster count")
    for slot in range(count):
        raw = cpu.read(VEHICLES+slot*STRIDE, STRIDE)
        rows.append(dict(design=struct.unpack_from("<h", raw, 10)[0], owner=raw[14],
                         xy=list(struct.unpack_from("<hh", raw)), damage=raw[16], morale=raw[36],
                         movement_spent=raw[40], state=struct.unpack_from("<I", raw, 4)[0],
                         links=list(struct.unpack_from("<hh", raw, 48))))
    return rows


def tile_items(cpu):
    return [cpu.i32(tile_address(xy) + 8) for xy in (defender.SOURCE, defender.TARGET)]


def modifiers(cpu, side):
    count = cpu.i32(art.BATTLE_STATE + side*4)
    if not 0 <= count <= 4:
        raise ProbeError("invalid modifier count")
    result = []
    for i in range(side*4, side*4 + count):
        label, nul, _ = cpu.read(art.DISPLAY_TEXT + 80*i, 80).partition(b"\0")
        if not nul or label.decode("ascii") not in strength.LABEL_POINTERS.values():
            raise ProbeError("unexpected tactical modifier label")
        result.append(dict(label=label.decode("ascii"), percent=cpu.i32(art.DISPLAY_PERCENT + 4*i)))
    return result


def probe(oracle, v):
    data, mutable, start = fixture(oracle.image, v)
    cpu = Checkpoints(oracle, FUNCTIONS, data.items(), mutable)
    crt.install(cpu)
    promotion.install_char_lower(cpu)
    visits = []

    def candidate():
        visits.append(dict(slot=cpu.reg("ebx"), strengths=None, score=None, leader=None))

    def strengths_returned():
        fp = cpu.reg("ebp")
        visits[-1]["strengths"] = [cpu.i32(fp-0x20), cpu.i32(fp-0x18)]

    def compare_score():
        visits[-1]["score"] = struct.unpack("<i", word(cpu.reg("esi")))[0]

    def leader():
        visits[-1]["leader"] = cpu.i32(cpu.reg("ebp")-0x14)

    cpu.watch.update({defender.VISIT: candidate, defender.STRENGTH_RETURN: strengths_returned,
                      defender.SCORE_COMPARE: compare_score, defender.SELECTION: leader})
    selected = promotion.call(cpu, defender.BEST, (start, 0, 0))
    if selected not in (1, 2):
        raise ProbeError("native selection did not identify a defender")
    steps = []

    def mark(step, **values):
        steps.append({"step": step, **values})

    mark("selection", visited=visits, selected=selected, roster=roster(cpu), tile_items=tile_items(cpu))

    # The output pointers target the following native caller frame directly.
    promotion.call(cpu, strength.BATTLE, (0, selected, FRAME-0x14, FRAME-0x1C, 0))
    mark("strength", raw=[cpu.frame(-0x14), cpu.frame(-0x1C)],
         effective_morale=[cpu.i32(basic.COMBAT_MORALE + 4*i) for i in (0, 1)],
         attacker_modifiers=modifiers(cpu, 0), defender_modifiers=modifiers(cpu, 1))
    # Caller ABI: attacker and defender record offsets, headless battle, retreat off.
    for offset, value in ((-4, 0), (-8, selected*STRIDE), (0x1C, 0), (-0x24, 0), (-0x80, 0)):
        cpu.cpu.mem_write(FRAME + offset, word(value))
    cpu.until(WEIGHTS[1], {WEIGHTS[2]}, {"ebp": FRAME, "esp": checkpoints.SP, "edi": 0, "esi": selected*STRIDE})
    mark("weights", hit_points=[cpu.frame(-0x60), cpu.frame(-0x5C)],
         damage_weights=[cpu.frame(-0x70), cpu.frame(-0x68)])
    rounds = []
    casualty = None

    def damaged(slot):
        nonlocal casualty
        casualty = slot
        rounds.append([cpu.u8(VEHICLES + i*STRIDE + 16) for i in (0, selected)])

    cpu.watch[0x5091F4] = lambda: damaged(selected)
    cpu.watch[0x509640] = lambda: damaged(0)
    cpu.until(0x5090D7, {0x509983})
    if casualty is None:
        raise ProbeError("terminal health checkpoint preceded the first damage write")
    survivor = selected if casualty == 0 else 0
    mark("rounds", damage=rounds, casualty=casualty, seed=cpu.i32(crt.SEED) & 0xFFFFFFFF)
    promotion.call(cpu, promotion.PROMOTE, (survivor,))
    before_kill = roster(cpu)
    mark("promotion", survivor=survivor, roster=before_kill, seed=cpu.i32(crt.SEED) & 0xFFFFFFFF)
    counters = elimination.COUNTERS
    promotion.call(cpu, elimination.KILL, (casualty, counters, counters+4, counters+8, survivor, 1))
    after_kill = roster(cpu)
    mark("elimination", roster=after_kill, counters=list(struct.unpack("<3i", cpu.read(counters, 12))),
         tile_items=tile_items(cpu),
         combat_totals=[cpu.i32(elimination.COMBAT_TOTAL + i*FACTION_STRIDE) for i in (1, 2)])
    live, = [i for i, unit in enumerate(after_kill) if unit["design"] == before_kill[survivor]["design"]]
    promotion.call(cpu, promotion.MONOLITH, (live,))
    mark("monolith", slot=live, roster=roster(cpu), tile_items=tile_items(cpu),
         seed=cpu.i32(crt.SEED) & 0xFFFFFFFF)
    for slot in range(len(after_kill)):
        level = promotion.call(cpu, promotion.MORALE, (slot, 1, 0))
        mark(f"effective_morale_slot_{slot}", slot=slot, level=level)
    return {"checkpoints": steps}


SOURCE_MODULES = (air_battle, basic, blocks, checkpoints, crt, defender, elimination, promotion, strength,
                  art, combat_morale_original, combat_psi_original, protocol)


if __name__ == "__main__":
    raise SystemExit(run_contract(__file__, ALGORITHM, validate, probe, FUNCTIONS,
                                  [Path(mod.__file__) for mod in SOURCE_MODULES]))
