"""Call battle_fight_2 in evaluation mode, then observe paired headless rounds."""

from itertools import product

from combat_tactical import crt, defender_original as defender
from combat_tactical.checkpoints import (
    CLAMP, SENTINEL, SP, STRIDE, VEHICLES, Checkpoints, table, word,
)
from original import ProbeError, _integer
from protocol import ProtocolError, _fields

FUNCTIONS = (
    ("battle_fight_2, entry through evaluation return", 0x506AF0, 0x5070C6),
    ("battle_fight_2, round and health checks", 0x5090D7, 0x5091FC),
    ("battle_fight_2, headless defender damage", 0x5092EA, 0x5092F5),
    ("battle_fight_2, retreat counter check", 0x50936C, 0x509377),
    ("battle_fight_2, headless attacker damage", 0x509629, 0x50964A),
    ("battle_fight_2, health check exit", 0x509983, 0x50998A),
    ("veh_at", 0x5BFE90, 0x5BFF9E), ("stack_fix", 0x5B8E10, 0x5B8E36),
    ("base_at", 0x4E3A50, 0x4E3B7F), CLAMP, *defender.FUNCTIONS, *crt.FUNCTIONS,
)
DEF_OUT = 0x03060000
OPTIONS = ("jet", "fighter", "scout", "aaa", "psi", "fusion")


def validate(v):
    _fields(v, {"stage", "attacker", "defenders", "site", "damage", "morale", "seed"})
    if v["stage"] != "air_battle" or v["attacker"] not in OPTIONS:
        raise ProtocolError("unsupported air evaluator attacker")
    if type(v["defenders"]) is not list or not 1 <= len(v["defenders"]) <= 2:
        raise ProtocolError("one or two defenders required")
    if any(p not in OPTIONS for p in v["defenders"]) or v["site"] not in ("land", "land_base", "airbase"):
        raise ProtocolError("unsupported stack or site")
    _integer(v["damage"], 0, 9, "first defender damage")
    _integer(v["morale"], 0, 6, "attacker morale")
    _integer(v["seed"], 0, 0xFFFFFFFF, "seed")


def rows():
    for attacker, defenders, site, damage, morale in product(
            ("jet", "fighter", "scout", "psi"), (["scout"], ["aaa"], ["jet"], ["fighter"],
             ["fighter", "aaa"], ["jet", "fusion"]), ("land", "airbase", "land_base"), (0, 5, 9), (1, 5)):
        yield dict(stage="air_battle", attacker=attacker, defenders=defenders, site=site, damage=damage,
                   morale=morale, seed=3 if morale == 5 else 19)


def unit(profile, morale, damage):
    return dict(profile=profile, morale=morale, damage=damage, designated=False)


def probe(oracle, v):
    stack = [unit(name, 2, v["damage"] if i == 0 else 0) for i, name in enumerate(v["defenders"])]
    profile = dict(attacker=unit(v["attacker"], v["morale"], 0), stack=stack,
                   chain=list(range(1, len(stack)+1)), start=1, site=v["site"], prefer_artillery=False)
    initial, mutable = defender.fixture(oracle.image, profile)
    data = dict(initial)
    del data[defender.STACK], data[defender.RETURN]
    mutable = [r for r in mutable if r[0] != defender.STACK]
    data.update({DEF_OUT: word(-1), 0x93F660: word(0), 0x9B228C: word(0)})
    data.update([table(oracle.image, 0x5B9BB8, 7*4)])
    cpu = Checkpoints(oracle, FUNCTIONS, data.items(), [*mutable, (DEF_OUT,DEF_OUT+4)],
                      arguments=(0, 1, *defender.TARGET, 0, 0, DEF_OUT))
    entry = 0x506AF0
    cpu.until(entry, [0x506EA6])
    mode = cpu.args(5)[4]
    cpu.until(0x506EA6, [0x50700D])
    fp = cpu.reg("ebp")
    strengths = [cpu.i32(fp+k) for k in (-0x14, -0x1C)]
    weights = [cpu.i32(fp+k) for k in (-0x70, -0x68)]
    cpu.until(0x50700D, [SENTINEL])
    slot = cpu.i32(DEF_OUT)
    if cpu.reg("esp") != SP+4 or not 1 <= slot <= len(stack):
        raise ProbeError("invalid native battle evaluation return")
    score = cpu.reg("eax")

    # A separate combat frame starts at the non-rendering round loop with the
    # native evaluation strengths and weights. Retreat and detachment are off.
    local = [(-4, 0), (-8, slot*STRIDE), (-0x14, strengths[0]), (-0x1C, strengths[1]),
             (-0x70, weights[0]), (-0x68, weights[1]), (-0x24, 0), (-0x80, 0), (0x1C, 0)]
    actors = [VEHICLES+16, VEHICLES+slot*STRIDE+16]
    cpu = Checkpoints(oracle, FUNCTIONS, [*data.items(), *crt.fixture(v["seed"])],
                      [*crt.MUTABLE, *((a,a+1) for a in actors)], local)
    crt.install(cpu)
    rounds = []
    def record():
        rounds.append([cpu.u8(addr) for addr in actors])
    cpu.watch[0x5091F4] = record
    cpu.watch[0x509640] = record
    cpu.until(0x5090D7, [0x509983])
    return dict(evaluation_score=score, defender_slot=slot, mode=mode, raw_strengths=strengths,
                damage_weights=weights, round_damage=rounds, rng_state=cpu.i32(crt.SEED) & 0xFFFFFFFF)
