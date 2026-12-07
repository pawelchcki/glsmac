"""Observe the Classic air evaluator return and separate headless battle loop."""

from classic_smac_combat import crt, defender_original as defender
from classic_smac_combat.checkpoints import Checkpoints, SENTINEL, SP, STRIDE, VEHICLES, table, word
from combat_tactical.air_battle import DEF_OUT, unit
from classic_smac_combat.resolution_frame import BattleFrame
from original import ProbeError

FUNCTIONS = (
    ("battle evaluation", 0x51AB20, 0x51B177),
    ("health check and round draw", 0x51D2BE, 0x51D3EA),
    ("headless defender damage", 0x51D4ED, 0x51D4F9),
    ("headless attacker damage", 0x51D7A1, 0x51D7C8),
    ("health exit", 0x51D945, 0x51D950),
    ("unit at coordinates", 0x5D7FE0, 0x5D80EA), ("stack_fix", 0x5D04D0, 0x5D04ED),
    ("bounded integer helper", 0x429660, 0x42967D), *defender.FUNCTIONS, *crt.FUNCTIONS,
)


def probe(oracle, v):
    stack = [unit(name, 2, v["damage"] if i == 0 else 0) for i, name in enumerate(v["defenders"])]
    profile = dict(attacker=unit(v["attacker"], v["morale"], 0), stack=stack,
                   chain=list(range(1, len(stack)+1)), start=1, site=v["site"], prefer_artillery=False)
    initial, mutable = defender.fixture(oracle.image, profile)
    data = dict(initial)
    del data[defender.STACK], data[defender.RETURN]
    mutable = [r for r in mutable if r[0] != defender.STACK]
    data.update({DEF_OUT: word(-1), 0x949308: word(0), 0x94929C: word(0)})
    data.update([table(oracle.image, 0x5D1264, 7*4)])
    cpu = Checkpoints(oracle, FUNCTIONS, data.items(), [*mutable, (DEF_OUT,DEF_OUT+4)],
                      arguments=(0, 1, *defender.TARGET, 0, 0, DEF_OUT))
    entry = 0x51AB20
    cpu.until(entry, [0x51AF3B])
    mode = cpu.args(5)[4]
    cpu.until(0x51AF3B, [0x51B0AB])
    fp = cpu.reg("esp")
    strengths = [cpu.i32(fp+k) for k in (0x18, 0x28)]
    weights = [cpu.i32(fp+k) for k in (0x8C, 0x40)]
    cpu.until(0x51B0AB, [SENTINEL])
    slot = cpu.i32(DEF_OUT)
    if cpu.reg("esp") != SP+4 or not 1 <= slot <= len(stack):
        raise ProbeError("invalid native battle evaluation return")
    score = cpu.reg("eax")

    # A separate combat frame starts at the non-rendering round loop with the
    # native evaluation strengths and weights. Retreat and detachment are off.
    local = [(0x20, 0), (0x1C, slot*STRIDE), (0x18, strengths[0]), (0x28, strengths[1]),
             (0x8C, weights[0]), (0x40, weights[1]), (0x30, 0), (0x48, 0)]
    actors = [VEHICLES+16, VEHICLES+slot*STRIDE+16]
    cpu = BattleFrame(oracle, FUNCTIONS, [*data.items(), *crt.fixture(v["seed"])],
                      [*crt.MUTABLE, *((a,a+1) for a in actors)], local)
    crt.install(cpu)
    rounds = []
    def record():
        rounds.append([cpu.u8(addr) for addr in actors])
    cpu.watch[0x51D3E2] = record
    cpu.watch[0x51D7BE] = record
    cpu.until(0x51D2BE, [0x51D949])
    return dict(evaluation_score=score, defender_slot=slot, mode=mode, raw_strengths=strengths,
                damage_weights=weights, round_damage=rounds, rng_state=cpu.i32(crt.SEED) & 0xFFFFFFFF)
