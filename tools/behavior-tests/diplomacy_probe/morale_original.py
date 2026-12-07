"""Observe probe-team morale and the original mission-rate formatter."""

import struct

from combat.trace_runner import run_adapter
from original import (
    FACTION_STRIDE, FUNCTIONS as BASE_FUNCTIONS, HAS_TECH, IMAGE_BASE, TECH_OWNERS,
    TECH_STRIDE, TECH_TABLE, ProbeError, _integer,
)
from protocol import ProtocolError, _fields


ALGORITHM = "probe.morale_and_mission_rates.v1"
MORALE = ("morale_veh (probe plan)", 0x005C0E40, 0x005C1143)
RATES = ("success_rates", 0x0059EEE0, 0x0059F11E)
BITMASK = ("bitmask", 0x0050BA00, 0x0050BA27)
PUBLISH = ("parse_says", 0x00625EC0, 0x00625F1A)
APPEND = ("strcat", 0x00645470, 0x00645550)
ITOA = ("itoa", 0x0064FC88, 0x0064FCB5)
DIGITS = ("integer conversion", 0x0064FCB5, 0x0064FD11)
TECH_QUERY = BASE_FUNCTIONS[HAS_TECH]
RATE_DEPENDENCIES = (BITMASK, PUBLISH, APPEND, ITOA, DIGITS)
FUNCTIONS = (MORALE, TECH_QUERY, RATES, *RATE_DEPENDENCIES)

SOCIAL_PROBE = 0x0096CC78
TELEPATHIC_MATRIX = 0x009A658C
BASE_OWNER = 0x0097D044
BASE_FACILITIES = 0x0097D0CC
BASE_STRIDE = 308
PROBE_PLAN = 11
COVERT_OPS = 34
SCRATCH = 0x009B86A0
PUBLISHED = 0x009BB5E8 + 256  # parse string slot 1
GENDER = 0x009BB5C0 + 4
PLURALITY = 0x009BB570 + 4
RATE_LITERALS = 0x006902B8
TECH_COUNT = 89


def word(value):
    return struct.pack("<i", value)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported probe morale contract")
    data = case["input"]
    _fields(data, {"actor", "target", "unit_morale", "actor_probe", "target_probe",
                   "telepathic_matrix", "technologies", "target_base", "algorithmic_enhancement",
                   "hunter_seeker", "risk"})
    for key, low, high in (("actor", 1, 7), ("target", 1, 7), ("unit_morale", 0, 6),
                           ("actor_probe", -4, 4), ("target_probe", -4, 4), ("risk", -1, 2)):
        _integer(data[key], low, high, key)
    if data["actor"] == data["target"]:
        raise ProtocolError("expected distinct actor and target")
    if data["telepathic_matrix"] not in ("absent", "own", "rival"):
        raise ProtocolError("unknown Telepathic Matrix host")
    if data["target_base"] not in ("none", "ordinary", "covert_ops"):
        raise ProtocolError("unknown target base profile")
    for key in ("algorithmic_enhancement", "hunter_seeker"):
        if type(data[key]) is not bool:
            raise ProtocolError(f"{key} must be a boolean")
    if data["hunter_seeker"] and not data["algorithmic_enhancement"]:
        raise ProtocolError("Hunter-Seeker bypass requires Algorithmic Enhancement")
    rows = data["technologies"]
    if not isinstance(rows, list) or len(rows) > 4:
        raise ProtocolError("expected up to four synthetic technology rows")
    seen = set()
    for row in rows:
        _fields(row, {"id", "improves_probe", "owners", "prerequisites"})
        _integer(row["id"], 0, 88, "technology id")
        _integer(row["owners"], 0, 255, "ownership mask")
        if type(row["improves_probe"]) is not bool or row["id"] in seen:
            raise ProtocolError("expected unique technology rows with boolean improve-probe flags")
        seen.add(row["id"])
        prereqs = row["prerequisites"]
        if not isinstance(prereqs, list) or len(prereqs) != 2:
            raise ProtocolError("expected two prerequisite IDs")
        for value in prereqs:
            _integer(value, -2, 87, "prerequisite")
    return data


def morale_fixture(data):
    actor = data["actor"]
    # Fixed vehicle slot 0, prototype 1. Tech rows without a declaration have
    # zero flags, both prerequisites set to zero, and no owners.
    technologies = bytearray(TECH_COUNT * TECH_STRIDE)
    owners = bytearray(TECH_COUNT)
    for row in data["technologies"]:
        offset = row["id"] * TECH_STRIDE
        technologies[offset] = 2 if row["improves_probe"] else 0
        struct.pack_into("<ii", technologies, offset + 36, *row["prerequisites"])
        owners[row["id"]] = row["owners"]
    host = data["telepathic_matrix"]
    return (
        (0x00952832, struct.pack("<h", 1)),
        (0x00952836, bytes([actor])),
        (0x0095284C, bytes([data["unit_morale"]])),
        (0x009AB892 + 52, bytes([PROBE_PLAN])),
        (SOCIAL_PROBE + FACTION_STRIDE * actor, word(data["actor_probe"])),
        (TELEPATHIC_MATRIX, word(-1 if host == "absent" else 0)),
        (BASE_OWNER, bytes([actor if host == "own" else data["target"]])),
        (TECH_TABLE, bytes(technologies)), (TECH_OWNERS, bytes(owners)),
    )


def observe(oracle, data):
    morale = oracle.execute(
        ALGORITHM, (0, 1, 0), morale_fixture(data), function=MORALE,
        dependencies=(TECH_QUERY[1:],), instruction_limit=2500, allow_argument_writes=True,
    )
    buffer_size = 64
    buffers = (
        (SCRATCH, bytes(buffer_size)), (PUBLISHED, bytes(buffer_size)),
        (GENDER, word(-1)), (PLURALITY, word(-1)),
    )
    target = data["target"]
    # Use the verified executable's own immutable rate punctuation and fixed
    # label. The string helper performs aligned word reads up to the terminator.
    offset = RATE_LITERALS - IMAGE_BASE
    fixture = (
        (RATE_LITERALS, oracle.image[offset:offset + 20]),
        (SOCIAL_PROBE + FACTION_STRIDE * target, word(data["target_probe"])),
        (BASE_FACILITIES + BASE_STRIDE + COVERT_OPS // 8,
         bytes([(1 << (COVERT_OPS % 8)) if data["target_base"] == "covert_ops" else 0])),
        (0x00945B30, word(data["algorithmic_enhancement"])),
        (0x00945B34, word(target)), (0x00945B38, word(data["hunter_seeker"])),
        (0x009BBFEC, word(0)), (0x009BBFF0, word(0)), *buffers,
    )
    ranges = tuple((start, start + len(value)) for start, value in buffers)
    base_slot = -1 if data["target_base"] == "none" else 1
    result, (scratch, published, gender, plurality) = oracle.execute(
        ALGORITHM, (1, morale, data["risk"], base_slot), fixture, function=RATES,
        dependencies=tuple(fn[1:] for fn in RATE_DEPENDENCIES), mutable=ranges,
        readback=ranges, instruction_limit=2500, allow_argument_writes=True,
    )
    text, terminator, _ = published.partition(b"\0")
    if not terminator or scratch.partition(b"\0")[0] != text:
        raise ProbeError("inconsistent rate publication")
    return {"effective_morale": morale, "rate_return": result, "rate_text": text.decode("ascii"),
            "parse_gender": struct.unpack("<i", gender)[0],
            "parse_plurality": struct.unpack("<i", plurality)[0]}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
