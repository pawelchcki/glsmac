"""Observe combat outcomes at bounded Classic tactical battle checkpoints."""

import struct

from classic_smac import combat as layout
from classic_smac.runtime import run
from classic_smac_deep import diplomacy_atrocity as diplomacy
from classic_smac_combat import air_battle, assault, crt, resolution_elimination
from classic_smac_combat.checkpoints import CHASSIS, DESIGNS, SP, STRIDE, VEHICLES, map_data, table, word
from classic_smac_combat.resolution_frame import BattleFrame
from combat_tactical.resolution_original import ALGORITHM, PLANS, TRIADS, validate as validate_input
from protocol import ProtocolError

BASE = layout.BASE_OWNER - 4
FACTION = layout.FACTION_STRIDE
WEAPON = layout.WEAPON_OFFENSE
ARMOR = layout.ARMOR_DEFENSE
LABEL_TABLE = 0x03020000
LABEL_POOL = 0x03021000
CLAMP = ("bounded integer helper", 0x429660, 0x42967D)
ROUND = (
    ("battle hit points and damage weights", 0x51AF40, 0x51B0AD),
    ("displayed combat odds", 0x51C24C, 0x51C4C2),
    ("round draw and defender damage", 0x51D38E, 0x51D3E4),
    ("attacker damage", 0x51D7A1, 0x51D7C0), CLAMP, *crt.FUNCTIONS,
)
BOMBARD = (
    ("bombardment roll and limits", 0x51C867, 0x51CA7F),
    ("headless bombardment writeback", 0x51CB8A, 0x51CBDF), CLAMP, *crt.FUNCTIONS,
)
COLLATERAL = (
    ("collateral sweep", 0x51E935, 0x51EB10), ("casualty decision", 0x51EB51, 0x51EBF1),
    ("stack disposition", 0x51EC44, 0x51ED20), ("stack_check", 0x5D0C40, 0x5D1263),
)
BASE_ASSAULT = (
    ("base assault casualties", 0x51ED1C, 0x51F01A),
    ("objective base", 0x5C3A20, 0x5C3AC3), layout.FACILITY_BIT,
)
ADJUST = (
    ("gas and difficulty strength adjustments", 0x51B9A6, 0x51BD8D),
    ("gas atrocity dispatch", 0x51C586, 0x51C61A),
    ("label lookup", 0x62E860, 0x62E87B), layout.FACILITY_BIT,
)
GAS = (("AI gas decision", 0x51B1ED, 0x51B497), ("has_abil", 0x5D6310, 0x5D6330))


def units(rows, psi="none", owner=2):
    vehicles, designs = bytearray(len(rows)*STRIDE), bytearray(len(rows)*STRIDE)
    for i, u in enumerate(rows):
        offset = i*STRIDE
        struct.pack_into("<hhh", vehicles, offset, 0 if i == 0 else 2, 0, 0)
        struct.pack_into("<h", vehicles, offset+10, i)
        vehicles[offset+14] = 1 if i == 0 else owner
        vehicles[offset+16] = u["damage"]
        struct.pack_into("<hh", vehicles, offset+48, i+1 if 0 < i < len(rows)-1 else -1, i-1 if i > 1 else -1)
        designs[offset+36:offset+40] = bytes([TRIADS.index(u["triad"]), 0, 0, u["reactor"]])
        designs[offset+42] = PLANS[u["plan"]]
    return [(VEHICLES, vehicles), (DESIGNS, designs), (WEAPON, bytes([255 if psi == "weapon" else 1])),
            (ARMOR, bytes([255 if psi == "armor" else 1])),
            *((CHASSIS+i*144, bytes([i])) for i in range(3))]


def mut(addr, size):
    return addr, addr+size


def changed_units(n):
    return [r for i in range(n) for r in (mut(VEHICLES+i*STRIDE+16, 1), mut(VEHICLES+i*STRIDE+4, 4))]


def damage(cpu, n):
    return [cpu.u8(VEHICLES+i*STRIDE+16) for i in range(n)]


def battle_round(oracle, v):
    rows = [v["attacker"], v["defender"]]
    data = units(rows, v["psi_source"]) + crt.fixture(v["seed"])
    local = [(0x20, 0), (0x1C, STRIDE), (0x18, v["offense"]), (0x28, v["defense"]), (0x48, 1)]
    cpu = BattleFrame(oracle, ROUND, data, [*crt.MUTABLE, *changed_units(2)], local)
    crt.install(cpu)
    cpu.until(0x51AF40, [0x51B0AB], {"ebp": 0, "edi": STRIDE, "esp": SP-20})
    hp = [cpu.slot(0x64), cpu.slot(0x68)]
    weights = [cpu.slot(0x8C), cpu.slot(0x40)]
    cpu.until(0x51C24C, [0x51C4BD], {"ebx": 0, "ebp": 0})
    odds = [cpu.reg("esi"), cpu.reg("edi")]
    cpu.until(0x51D38E, [0x51D3E2, 0x51D7BE])
    return dict(hit_points=hp, damage_weights=weights, displayed_odds=odds,
                damage_after=damage(cpu, 2), rng_state=cpu.i32(crt.SEED) & 0xFFFFFFFF)


def bombard(oracle, v):
    u = v["defender"]
    tiles = bytearray(88)
    tiles[44] = 0x20 if u["triad"] == "sea" else 0x60
    struct.pack_into("<I", tiles, 44+8, {"bunker": 0x800, "base": 1, "clear": 0}[v["site"]])
    data = [*units([u, u]), *map_data(4, 1, tiles), *crt.fixture(v["seed"]),
            (0x9BA438, word(1)+word(1)), (0x9BA530, b"".join(word(c) for c in v["caps"]))]
    local = [(0x2C, 0 if v["site"] == "base" else -1), (0x18, v["offense"]),
             (0x28, v["defense"]), (0x150, 2), (0x154, 0), (0x48, 0)]
    cpu = BattleFrame(oracle, BOMBARD, data, [*changed_units(2), *crt.MUTABLE], local)
    crt.install(cpu)
    cpu.until(0x51C867, [0x51C8CF], {"ebp": STRIDE, "esp": SP-24})
    rolled = cpu.reg("edi")
    cpu.until(0x51C8CF, [0x51CA73])
    limit, applied = cpu.reg("esi"), cpu.reg("ebx")
    cpu.until(0x51CA73, [0x51CBDB])
    return dict(rolled_damage=rolled, minimum_hp=limit, applied_damage=applied,
                damage_after=damage(cpu, 2)[1], state=cpu.i32(VEHICLES+STRIDE+4),
                rng_state=cpu.i32(crt.SEED) & 0xFFFFFFFF)


def collateral(oracle, v):
    rows = [v["attacker"], *v["stack"]]
    tiles = bytearray(88)
    tiles[44] = 0x60 if v["site"] == "land" else 0x20
    tiles[46] = v["owner"]
    tiles[52] = 3 if v["site"] == "sea_base" else 2
    data = [*units(rows, v["psi_source"], v["owner"]), *map_data(4, 1, tiles),
            table(oracle.image, 0x5D1264, 3*4)]
    primary = v["primary"]
    local = [(0x20, 0), (0x1C, primary*STRIDE), (0x24, primary), (0x154, 0), (0x30, 1), (0x38, 0)]
    cpu = BattleFrame(oracle, COLLATERAL, data, changed_units(len(rows)), local)
    visited = []
    cpu.watch[0x51E972] = lambda: visited.append(cpu.reg("edi"))
    cpu.until(0x51E935, [0x51EB0C], {"ebx": primary, "edi": primary*STRIDE, "esp": SP-8})
    after = damage(cpu, len(rows))[1:]
    dispositions = []
    # Observe the casualty test for each post-sweep slot before deletion can renumber it.
    for slot in visited:
        dest = cpu.until(0x51EB51, [0x51EBC7, 0x51EBEF], {"esi": slot, "esp": SP})
        dispositions.append("battle_kill" if dest == 0x51EBC7 else "keep")
    # Independent surviving-stack disposition on the declared original membership.
    dest = cpu.until(0x51EC44, [0x51ECF8, 0x51ED1C], {"ebx": 1, "esp": SP})
    return dict(visited=visited, damage_after=after, damaged_count=cpu.slot(0x38),
                state_after=[cpu.i32(VEHICLES+i*STRIDE+4) for i in visited],
                casualty_decisions=dispositions, stack_disposition="wipe" if dest == 0x51ECF8 else "keep")


def base_casualties(oracle, v):
    base = bytearray(304)
    struct.pack_into("<hh", base, 0, 2, 0)
    base[4:7] = bytes([2, 2, v["population"]])
    base[140] = {"perimeter": 16, "tachyon": 32}.get(v["protection"], 0)
    struct.pack_into("<I", base, 52, 0x8000 if v["objective"] else 0)
    tiles = bytearray(88)
    tiles[0] = 32 if v["launch_water"] else 96
    tiles[44:47] = bytes([96, 0, 2])
    tiles[52] = 3 if v["occupied"] else 1
    data = [*map_data(4, 1, tiles), (BASE, base), (0x959FA4, word(0)), (0x959FC8, word(0)),
            (0x95A030, word(0 if v["protection"] == "citizens" else -1)), (0x959FF0, word(4)),
            (0x95D1B0+2*FACTION, word(v["difficulty"])), (VEHICLES, bytes(52)), (DESIGNS, bytes(52)),
            (WEAPON, b"\x01")]
    local = [(0x2C, 0), (0x3C, 0), (0x34, 0), (0x14, 2), (0x10, 1),
             (0xA0, 2*FACTION), (0x5C, int(v["gas"])), (0x30, 1), (0x150, 2), (0x154, 0)]
    cpu = BattleFrame(oracle, BASE_ASSAULT, data, [mut(BASE+6, 1), mut(BASE+12, 1), mut(BASE+48, 4)], local)
    dest = cpu.until(0x51ED1C, [0x51EEE2, 0x51EFC2, 0x51F009, 0x51F011], {"ebx": 0})
    return dict(population_after=cpu.u8(BASE+6), intel_for_attacker=cpu.u8(BASE+12),
                state=cpu.i32(BASE+48), next_action={0x51EEE2:"base_kill", 0x51EFC2:"base_kill",
                                                     0x51F009:"spot_base", 0x51F011:"continue"}[dest])


def adjust(oracle, v):
    a, d = v["attacker_owner"], v["defender_owner"]
    human = {"attacker": 1 << a, "defender": 1 << d, "neither": 0}[v["human"]]
    base = bytearray(304)
    struct.pack_into("<hh", base, 0, 2, 0)
    base[4], base[6], base[140] = d, 4, 2 if v["hq"] else 0
    vehicles = bytearray(104)
    vehicles[14], vehicles[STRIDE+14] = a, d
    struct.pack_into("<hh", vehicles, STRIDE, 2, 0)
    struct.pack_into("<h", vehicles, STRIDE+10, 1)
    vehicles[STRIDE+39] = (1 << d) if v["visible"] else 0
    designs = bytearray(104)
    designs[42], designs[STRIDE+42] = 1, 9 if v["former"] else 1
    data = [(0x9C15B8, word(LABEL_TABLE)), (LABEL_TABLE+0x554, word(LABEL_POOL+4)),
            (0x9C159C, word(LABEL_POOL)), (0x9C15A4, word(16)), (LABEL_POOL, bytes(4)+b"nerve_gas\0\0\0"),
            (0x91F2EC, word(0)), (0x91F04C, word(0)), (0x91F06C, bytes(80)),
            (0x949308, word(0)), (0x9430D4, word(7)), (0x959FF0, word(human)),
            (0x959FDC, word(v["turn"])), (0x95E200+d*FACTION, word(v["bases"])),
            (0x95D1AC+d*FACTION, word(3)), (0x95D1B0+a*FACTION, word(v["difficulty"])),
            (0x95D1B0+d*FACTION, word(v["difficulty"])), (BASE, base), (VEHICLES, vehicles),
            (DESIGNS, designs), (0x959FC8, word(0)), (CHASSIS, b"\0")]
    local = [(0x5C, int(v["gas"])), (0x18, v["offense"]), (0x28, v["defense"]),
             (0x20, 0), (0x1C, STRIDE), (0x10, a), (0x14, d), (0x84, 1 << a), (0x2C, 0 if v["base"] else -1)]
    cpu = BattleFrame(oracle, ADJUST, data, [mut(0x91F2EC,4), mut(0x91F04C,4), mut(0x91F06C,80)], local)
    cpu.until(0x51B9A6, [0x51BA21])
    gas_strength = cpu.slot(0x18)
    cpu.until(0x51BA21, [0x51BD8B])
    dest = cpu.until(0x51C586, [0x51C5A4, 0x51C608])
    return dict(after_gas=gas_strength, final_strengths=[cpu.slot(0x18), cpu.slot(0x28)],
                modifier=cpu.read(0x91F06C,80).split(b"\0")[0].decode("ascii"),
                modifier_percent=cpu.i32(0x91F04C),
                atrocity_arguments=cpu.args(3) if dest == 0x51C5A4 else [])


def gas_decision(oracle, v):
    actor, victim = 1, 2
    veh = bytearray(104)
    struct.pack_into("<h", veh, STRIDE+10, 1)
    veh[14], veh[STRIDE+14] = actor, victim
    designs = bytearray(104)
    if v["ability"]:
        struct.pack_into("<I", designs, 32, 0x100000)
    faction = bytearray(FACTION)
    status = {"retaliation": 0x40000, "revenge": 0x20, "vendetta": 0x10}.get(v["policy"], 0)
    struct.pack_into("<I", faction, 0, 0x1000000 if v["policy"] == "wanton" else 0)
    struct.pack_into("<I", faction, 0x18+4*victim, status)
    data = [(VEHICLES, veh), (DESIGNS, designs), (WEAPON, bytes([255 if v["weapon_psi"] else 4])),
            (ARMOR, bytes([255 if v["armor_psi"] else 2])), (0x9430D4, word(victim)), (0x949308, word(0)),
            (0x94929C, word(2 if v["apply"] else 1)), (0x959FF0, word(4)), (0x959FA4, word(0)),
            (0x95A0C4, word(int(v["repealed"]))), (0x95A0C8, word(0)),
            (0x95D1A8+actor*FACTION, faction), (0x95D1A8+victim*FACTION, bytes(FACTION))]
    cpu = BattleFrame(oracle, GAS, data, [mut(VEHICLES+4,4)],
                      [(0x1C, STRIDE), (0x10, actor), (0x84, 1 << actor), (0x14, victim)])
    cpu.until(0x51B1ED, [0x51B493], {"ebp": 0, "edi": STRIDE, "ebx": 1 << actor})
    selected = cpu.slot(0x5C)
    outcome = adjust(oracle, dict(attacker_owner=actor, defender_owner=victim, former=False, visible=True,
                                  human="defender", difficulty=3, turn=100,
                                  base=v["base"], hq=False, bases=2, gas=selected,
                                  offense=255, defense=129))
    result = dict(state=cpu.i32(VEHICLES+4), activated=selected,
                  offense=outcome["after_gas"], atrocity_arguments=outcome["atrocity_arguments"])
    if outcome["atrocity_arguments"]:
        a, d, initial = outcome["atrocity_arguments"]
        profile = dict(actor=a, victim=d, event="ordinary", difficulty=3, repeals=int(v["repealed"]),
                       reinstatements=0, atrocities=0, major_atrocities=0, blemishes=0, gifts=0, sanctions=0,
                       actor_human=False, skip_initial_check=bool(initial),
                       actor_status=status, victim_status=0, victim_agenda=0, sunspots=0)
        result["diplomacy_after"] = diplomacy.observe(oracle, profile)
    return result


STAGES = {
    "round": battle_round,
    "bombard": bombard,
    "collateral": collateral,
    "base": base_casualties,
    "adjust": adjust,
    "gas_decision": gas_decision,
    "air_battle": air_battle.probe,
    "amphibious": assault.probe,
    "elimination": resolution_elimination.probe,
}
FUNCTIONS = {ALGORITHM: tuple(dict.fromkeys((
    *ROUND, *BOMBARD, *COLLATERAL, *BASE_ASSAULT, *ADJUST, *GAS,
    *air_battle.FUNCTIONS, *assault.FUNCTIONS, *resolution_elimination.FUNCTIONS, *diplomacy.FUNCTIONS,
    ("sanctions after notice dismissal", 0x575886, 0x575898),
)))}


def validate(algorithm, values):
    if algorithm != ALGORITHM:
        raise ProtocolError("unknown Classic resolution algorithm")
    validate_input(values)
    if values["stage"] not in STAGES:
        raise ProtocolError("unsupported Classic resolution stage")


def probe(oracle, algorithm, values):
    return STAGES[values["stage"]](oracle, values)


if __name__ == "__main__":
    raise SystemExit(run(probe, FUNCTIONS, validate))
