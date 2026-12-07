"""Observe later battle_fight_2 stages with synthetic native caller frames."""

from pathlib import Path
import struct

from combat_tactical import air_battle, assault, crt, elimination
from combat_tactical.checkpoints import (
    CHASSIS, CLAMP, DESIGNS, SP, STRIDE, VEHICLES, Checkpoints, map_data, table, word,
)
from diplomacy_probe import atrocity_original as diplomacy
from economy.reference_runner import run_contract
from original import _integer
from protocol import ProtocolError, _fields

ROOT = Path(__file__).resolve().parents[1]
ALGORITHM = "combat.tactical_resolution.v1"
FACBIT = ("facility bitfield", 0x50BA00, 0x50BA27)
ROUND = (
    ("battle_fight_2, post-strength hit points and round damage weights", 0x506EAB, 0x50700F),
    ("battle_fight_2, displayed odds", 0x50803A, 0x5082A7),
    ("battle_fight_2, round draw and damage writes", 0x5091A5, 0x5091FC),
    ("battle_fight_2, attacker damage", 0x509629, 0x509644), CLAMP, *crt.FUNCTIONS,
)
BOMBARD = (
    ("battle_fight_2, bombardment draw and cap", 0x5085E5, 0x5087F7),
    ("battle_fight_2, headless bombardment writeback", 0x5088E3, 0x508941), CLAMP, *crt.FUNCTIONS,
)
COLLATERAL = (
    ("battle_fight_2, collateral stack sweep", 0x50A90F, 0x50AAE3),
    ("battle_fight_2, casualty decision", 0x50AB1E, 0x50ABD3),
    ("battle_fight_2, surviving stack disposition", 0x50AC0D, 0x50AC8E),
    ("stack_check", 0x5B9580, 0x5B9BB8), CLAMP,
)
ADJUST = (
    ("battle_fight_2, nerve gas and difficulty", 0x5078E2, 0x507C5F),
    ("battle_fight_2, gas atrocity dispatch", 0x50835D, 0x5083AC),
    ("modifier label lookup", 0x6169A0, 0x6169BB),
    ("copy label entry", 0x645460, 0x645467), ("copy label body", 0x6454D1, 0x645550), FACBIT,
)
BASE_ASSAULT = (
    ("battle_fight_2, base assault casualties", 0x50AC8B, 0x50AEC2),
    ("tile water predicate", 0x5001E0, 0x500211), ("tile occupant", 0x500250, 0x500288),
    ("objective base predicate", 0x5AC060, 0x5AC10C),
    ("facility predicate", 0x421670, 0x4216E9), FACBIT, ("project owner", 0x4F80D0, 0x4F8103),
)
GAS = (("battle_fight_2, nerve-gas use decision", 0x507132, 0x5073DB),
       ("has_abil", 0x5BF1F0, 0x5BF310))
FUNCTIONS = tuple(dict.fromkeys((*ROUND, *BOMBARD, *COLLATERAL, *ADJUST, *BASE_ASSAULT, *GAS,
                                 diplomacy.ATROCITY, diplomacy.MAJOR, diplomacy.REPUTATION, *diplomacy.PARSERS,
                                 *air_battle.FUNCTIONS, *assault.FUNCTIONS, *elimination.FUNCTIONS)))
PLANS = dict(combat=1, colony=8, former=9, supply=10, probe=11, artifact=12)
TRIADS = ("land", "sea", "air")
BASE = 0x97D040
FACTION = 0x20CC
WEAPON = 0x94AE68
ARMOR = 0x94F280
LABEL_TABLE = 0x03020000
LABEL_POOL = 0x03021000
FIELDS = {
    "round": ("offense", "defense", "attacker", "defender", "psi_source", "seed"),
    "bombard": ("offense", "defense", "defender", "site", "caps", "seed"),
    "collateral": ("attacker", "stack", "primary", "site", "psi_source", "owner"),
    "base": ("population", "gas", "protection", "objective", "occupied", "launch_water", "difficulty"),
    "gas_decision": ("ability", "weapon_psi", "armor_psi", "base", "policy", "repealed", "apply"),
    "adjust": ("offense", "defense", "gas", "turn", "attacker_owner", "defender_owner", "human", "difficulty", "base", "bases", "hq", "former", "visible"),
}


def choice(value, options, name):
    if type(value) is not str or value not in options:
        raise ProtocolError(f"unknown {name}")


def validate_unit(u):
    _fields(u, {"triad", "plan", "reactor", "damage"})
    choice(u["triad"], TRIADS, "triad")
    choice(u["plan"], PLANS.keys(), "plan")
    _integer(u["reactor"], 1, 4, "reactor")
    _integer(u["damage"], 0, (1 if u["plan"] == "artifact" else 10*u["reactor"])-1, "damage")


def validate(v):
    kind = v.get("stage")
    if kind == "amphibious":
        return assault.validate(v)
    if kind == "air_battle":
        return air_battle.validate(v)
    if kind == "elimination":
        return elimination.validate(v)
    if type(kind) is not str or kind not in FIELDS:
        raise ProtocolError("unknown battle stage")
    _fields(v, {"stage", *FIELDS[kind]})
    for key in ("attacker", "defender"):
        if key in v:
            validate_unit(v[key])
    for key, lo, hi in (("offense", 1, 1024), ("defense", 1, 1024), ("seed", 0, 2**32-1),
                        ("population", 1, 63), ("turn", 1, 100), ("difficulty", 0, 5),
                        ("bases", 1, 8), ("owner", 0, 7)):
        if key in v:
            _integer(v[key], lo, hi, key)
    for key in ("gas", "objective", "occupied", "launch_water", "base", "hq", "former", "visible"):
        if key in v and type(v[key]) is not bool:
            raise ProtocolError(f"expected boolean {key}")
    if kind == "round":
        for key in ("offense", "defense"):
            _integer(v[key], 1, 64, key)
    if "psi_source" in v:
        choice(v["psi_source"], ("none", "weapon", "armor"), "psi source")
    if kind == "gas_decision":
        for key in ("ability", "weapon_psi", "armor_psi", "base", "repealed", "apply"):
            if type(v[key]) is not bool:
                raise ProtocolError(f"expected boolean {key}")
        choice(v["policy"], ("neutral", "retaliation", "wanton", "revenge", "vendetta"), "AI policy")
    if kind == "adjust":
        _integer(v["attacker_owner"], 0, 1, "attacker_owner")
        if type(v["defender_owner"]) is not int or v["defender_owner"] not in (0, 2):
            raise ProtocolError("unsupported defender faction")
        if v["defender_owner"] == 0 and (v["attacker_owner"] == 0 or v["human"] == "defender" or v["base"]):
            raise ProtocolError("wild defender requires a rival attacker, computer control and no base")
        choice(v["human"], ("attacker", "defender", "neither"), "human faction")
        if v["attacker_owner"] == 0 and v["human"] == "attacker":
            raise ProtocolError("native faction is computer controlled")
    if kind == "base":
        choice(v["protection"], ("none", "perimeter", "tachyon", "citizens"), "base protection")
    if kind == "bombard":
        choice(v["site"], ("clear", "bunker", "base"), "bombardment site")
        if type(v["caps"]) is not list or len(v["caps"]) != 3:
            raise ProtocolError("expected base/bunker, open and sea damage limits")
        for cap in v["caps"]:
            _integer(cap, 0, 100, "damage percent")
    if kind == "collateral":
        stack = v["stack"]
        if type(stack) is not list or not 1 <= len(stack) <= 5:
            raise ProtocolError("expected one to five linked defenders")
        for u in stack:
            validate_unit(u)
        _integer(v["primary"], 1, len(stack), "primary slot")
        choice(v["site"], ("land", "ocean", "sea_base"), "stack site")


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
    local = [(-4, 0), (-8, STRIDE), (-0x14, v["offense"]), (-0x1C, v["defense"]), (0x1C, 1)]
    cpu = Checkpoints(oracle, ROUND, data, [*crt.MUTABLE, *changed_units(2)], local)
    crt.install(cpu)
    cpu.until(0x506EAB, [0x507007], {"edi": 0, "esi": STRIDE})
    # This last assignment is itself part of the original weight calculation.
    cpu.until(0x507007, [0x50700D])
    hp = [cpu.frame(-0x60), cpu.frame(-0x5C)]
    weights = [cpu.frame(-0x70), cpu.frame(-0x68)]
    # Displayed odds and the next round are separate paths through the caller.
    cpu.until(0x50803A, [0x5082A2], {"ebx": 0, "esi": 0, "esp": SP})
    odds = [cpu.reg("esi"), cpu.reg("edi")]
    cpu.until(0x5091A5, [0x5091F4, 0x509640], {"esp": SP})
    return dict(hit_points=hp, damage_weights=weights, displayed_odds=odds,
                damage_after=damage(cpu, 2), rng_state=cpu.i32(crt.SEED) & 0xFFFFFFFF)


def bombard(oracle, v):
    u = v["defender"]
    tiles = bytearray(88)
    tiles[44] = 0x20 if u["triad"] == "sea" else 0x60
    struct.pack_into("<I", tiles, 44+8, {"bunker": 0x800, "base": 1, "clear": 0}[v["site"]])
    data = [*units([u, u]), *map_data(4, 1, tiles), *crt.fixture(v["seed"]),
            (0x949748, word(1)+word(1)), (0x949840, b"".join(word(c) for c in v["caps"]))]
    local = [(-8, STRIDE), (-0x20, 0 if v["site"] == "base" else -1), (-0x14, v["offense"]),
             (-0x1c, v["defense"]), (0x10, 2), (0x14, 0), (0x1c, 0)]
    cpu = Checkpoints(oracle, BOMBARD, data, [*changed_units(2), *crt.MUTABLE], local)
    crt.install(cpu)
    cpu.until(0x5085E5, [0x50864B], {"ebx": STRIDE})
    rolled = cpu.reg("edi")
    cpu.until(0x50864B, [0x5087EC])
    limit, applied = cpu.reg("esi"), cpu.reg("ebx")
    cpu.until(0x5087EC, [0x508936])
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
            table(oracle.image, 0x5B9BB8, 3*4)]
    primary = v["primary"]
    local = [(-4, 0), (-8, primary*STRIDE), (-0x18, primary), (0x14, 0), (0x20, 1), (0x18, 0)]
    cpu = Checkpoints(oracle, COLLATERAL, data, changed_units(len(rows)), local)
    visited = []
    cpu.watch[0x50A94B] = lambda: visited.append(cpu.reg("edi"))
    cpu.until(0x50A90F, [0x50AAE0], {"esi": primary, "edi": primary*STRIDE, "esp": SP})
    after = damage(cpu, len(rows))[1:]
    dispositions = []
    # Observe the casualty test for each post-sweep slot before deletion can renumber it.
    for slot in visited:
        dest = cpu.until(0x50AB1E, [0x50AB9B, 0x50ABC9], {"edi": slot, "esp": SP})
        dispositions.append("battle_kill" if dest == 0x50AB9B else "keep")
    # Independent surviving-stack disposition on the declared original membership.
    dest = cpu.until(0x50AC0D, [0x50AC7C, 0x50AC8B], {"edi": 1, "esp": SP})
    return dict(visited=visited, damage_after=after, damaged_count=cpu.frame(0x18),
                state_after=[cpu.i32(VEHICLES+i*STRIDE+4) for i in visited],
                casualty_decisions=dispositions, stack_disposition="wipe" if dest == 0x50AC7C else "keep")


def base_casualties(oracle, v):
    base = bytearray(308)
    struct.pack_into("<hh", base, 0, 2, 0)
    base[4:7] = bytes([2, 2, v["population"]])
    base[140] = {"perimeter": 16, "tachyon": 32}.get(v["protection"], 0)
    struct.pack_into("<I", base, 52, 0x8000 if v["objective"] else 0)
    tiles = bytearray(88)
    tiles[0] = 32 if v["launch_water"] else 96
    tiles[44:47] = bytes([96, 0, 2])
    tiles[52] = 3 if v["occupied"] else 1
    data = [*map_data(4, 1, tiles), (BASE, base), (0x9A649C, word(0)), (0x9A64C0, word(0)),
            (0x9A6528, word(0 if v["protection"] == "citizens" else -1)), (0x9A64E8, word(4)),
            (0x96C9E8+2*FACTION, word(v["difficulty"])), (VEHICLES, bytes(52)), (DESIGNS, bytes(52)),
            (WEAPON, b"\x01")]
    local = [(-0x20, 0), (-0x28, 0), (-0x2c, 0), (-0xc, 2), (-0x10, 1),
             (-0x98, 2*FACTION), (-0x3c, int(v["gas"])), (0x10, 2), (0x14, 0)]
    cpu = Checkpoints(oracle, BASE_ASSAULT, data, [mut(BASE+6, 1), mut(BASE+12, 1), mut(BASE+48, 4)], local)
    dest = cpu.until(0x50AC8B, [0x50ADA8, 0x50AE77, 0x50AEB7, 0x50AEBF], {"edi": 0})
    return dict(population_after=cpu.u8(BASE+6), intel_for_attacker=cpu.u8(BASE+12),
                state=cpu.i32(BASE+48), next_action={0x50ADA8:"base_kill", 0x50AE77:"base_kill",
                                                     0x50AEB7:"spot_base", 0x50AEBF:"continue"}[dest])


def adjust(oracle, v):
    a, d = v["attacker_owner"], v["defender_owner"]
    human = {"attacker": 1 << a, "defender": 1 << d, "neither": 0}[v["human"]]
    base = bytearray(308)
    struct.pack_into("<hh", base, 0, 2, 0)
    base[4], base[6], base[140] = d, 4, 2 if v["hq"] else 0
    vehicles = bytearray(104)
    vehicles[14], vehicles[STRIDE+14] = a, d
    struct.pack_into("<hh", vehicles, STRIDE, 2, 0)
    struct.pack_into("<h", vehicles, STRIDE+10, 1)
    vehicles[STRIDE+39] = (1 << d) if v["visible"] else 0
    designs = bytearray(104)
    designs[42], designs[STRIDE+42] = 1, 9 if v["former"] else 1
    data = [(0x9B90F8, word(LABEL_TABLE)), (LABEL_TABLE+0x554, word(LABEL_POOL+4)),
            (0x9B90DC, word(LABEL_POOL)), (0x9B90E4, word(16)), (LABEL_POOL, bytes(4)+b"nerve_gas\0\0\0"),
            (0x915614, word(0)), (0x9155F0, word(0)), (0x90F554, bytes(80)),
            (0x93F660, word(0)), (0x939284, word(7)), (0x9A64E8, word(human)),
            (0x9A64D4, word(v["turn"])), (0x96DA3C+d*FACTION, word(v["bases"])),
            (0x96C9E4+d*FACTION, word(3)), (0x96C9E8+a*FACTION, word(v["difficulty"])),
            (0x96C9E8+d*FACTION, word(v["difficulty"])), (BASE, base), (VEHICLES, vehicles),
            (DESIGNS, designs), (0x9A64C0, word(0)), (CHASSIS, b"\0")]
    local = [(-0x3c, int(v["gas"])), (-0x14, v["offense"]), (-0x1c, v["defense"]),
             (-4, 0), (-8, STRIDE), (-0x10, a), (-0xc, d), (-0x4c, 1 << a), (-0x20, 0 if v["base"] else -1)]
    cpu = Checkpoints(oracle, ADJUST, data, [mut(0x915614,4), mut(0x9155F0,4), mut(0x90F554,80)], local)
    cpu.until(0x5078E2, [0x507944])
    gas_strength = cpu.frame(-0x14)
    cpu.until(0x507944, [0x507C5C])
    dest = cpu.until(0x50835D, [0x508379, 0x5083AC])
    return dict(after_gas=gas_strength, final_strengths=[cpu.frame(-0x14), cpu.frame(-0x1c)],
                modifier=cpu.read(0x90F554,80).split(b"\0")[0].decode("ascii"),
                modifier_percent=cpu.i32(0x9155F0),
                atrocity_arguments=cpu.args(4) if dest == 0x508379 else [])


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
            (ARMOR, bytes([255 if v["armor_psi"] else 2])), (0x939284, word(victim)), (0x93F660, word(0)),
            (0x93E904, word(2 if v["apply"] else 1)), (0x9A64E8, word(4)), (0x9A649C, word(0)),
            (0x9A6638, word(int(v["repealed"]))), (0x9A663C, word(0)),
            (0x96C9E0+actor*FACTION, faction), (0x96C9E0+victim*FACTION, bytes(FACTION))]
    cpu = Checkpoints(oracle, GAS, data, [mut(VEHICLES+4,4)],
                      [(-8, STRIDE), (-0x10, actor), (-0x4c, 1 << actor)])
    cpu.until(0x507132, [0x5073D8], {"edi": 0, "ebx": victim})
    selected = cpu.frame(-0x3c)
    outcome = adjust(oracle, dict(attacker_owner=actor, defender_owner=victim, former=False, visible=True,
                                  human="defender", difficulty=3, turn=100,
                                  base=v["base"], hq=False, bases=2, gas=selected,
                                  offense=255, defense=129))
    result = dict(state=cpu.i32(VEHICLES+4), activated=selected,
                  offense=outcome["after_gas"], atrocity_arguments=outcome["atrocity_arguments"])
    if outcome["atrocity_arguments"]:
        a, d, initial, species = outcome["atrocity_arguments"]
        profile = dict(actor=a, victim=d, event="ordinary", difficulty=3, repeals=int(v["repealed"]),
                       reinstatements=0, atrocities=0, major_atrocities=0, blemishes=0, gifts=0, sanctions=0,
                       actor_human=False, skip_initial_check=bool(initial), skip_species_check=bool(species),
                       actor_status=status, victim_status=0, victim_agenda=0, sunspots=0)
        result["diplomacy_after"] = diplomacy.observe(oracle, profile)
    return result


STAGES = {"amphibious": assault.probe, "gas_decision": gas_decision, "air_battle": air_battle.probe, "elimination": elimination.probe, "round": battle_round, "bombard": bombard, "collateral": collateral, "base": base_casualties, "adjust": adjust}


def probe(oracle, v):
    return STAGES[v["stage"]](oracle, v)


if __name__ == "__main__":
    raise SystemExit(run_contract(__file__, ALGORITHM, validate, probe, FUNCTIONS,
                                 [ROOT/"economy/blocks.py", ROOT/"combat_tactical/checkpoints.py", Path(crt.__file__), Path(air_battle.__file__),
                                  Path(air_battle.defender.__file__), Path(elimination.__file__), Path(assault.__file__),
                                  Path(diplomacy.__file__)]))
