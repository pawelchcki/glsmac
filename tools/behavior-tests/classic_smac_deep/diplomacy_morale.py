"""Classic probe morale followed by the original published mission-rate string."""

import struct

from classic_smac.combat import (
    BASE_OWNER, BASE_STRIDE, BASIC_DEPENDENCIES, FACTION_STRIDE, PROTOTYPES, VEHICLES,
)
from classic_smac.core import FUNCTIONS as CORE, TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from classic_smac.runtime import IMAGE_BASE
from diplomacy_probe.morale_original import ALGORITHM, PROBE_PLAN, TECH_COUNT
from original import HAS_TECH, ProbeError


MORALE = BASIC_DEPENDENCIES[1]
TECH_QUERY = CORE[HAS_TECH][0]
RATES = ("success_rates", 0x5B6D20, 0x5B6F3F)
PUBLISH = ("parse_says", 0x633910, 0x63398A)
RATE_DEPENDENCIES = (PUBLISH, ("itoa", 0x66F9B4, 0x66F9E1),
                     ("integer conversion", 0x66F9E1, 0x66FA3D))
FUNCTIONS = (MORALE, TECH_QUERY, RATES, *RATE_DEPENDENCIES)
SOCIAL_PROBE = 0x95D440
TELEPATHIC_MATRIX = 0x95A094
SCRATCH = 0x9C0B88
PUBLISHED = 0x9C39F4 + 256
GENDER = 0x9C39CC + 4
PLURALITY = 0x9C397C + 4


def word(value):
    return struct.pack("<i", value)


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
        (VEHICLES + 10, struct.pack("<h", 1)),
        (VEHICLES + 14, bytes([actor])),
        (VEHICLES + 36, bytes([data["unit_morale"]])),
        (PROTOTYPES + 42 + 52, bytes([PROBE_PLAN])),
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
    # Punctuation and the fixed label are immutable strings in this image.
    literals = []
    for address in (0x6AF404, 0x6A68D4, 0x6A67E4):
        offset = address - IMAGE_BASE
        end = oracle.image.index(0, offset)
        literals.append((address, oracle.image[offset:end + 1]))
    fixture = (
        *literals, (SOCIAL_PROBE + FACTION_STRIDE * target, word(data["target_probe"])),
        (0x94F79C, word(target)), (0x9C43F8, bytes(8)), *buffers,
    )
    if data["target_base"] == "ordinary":
        fixture += ((BASE_OWNER + BASE_STRIDE, bytes([target])),
                    (BASE_OWNER + BASE_STRIDE + 0x88, bytes(5)))
    ranges = tuple((start, start + len(value)) for start, value in buffers)
    result, (scratch, published, gender, plurality) = oracle.execute(
        ALGORITHM, (1, morale, data["risk"]), fixture, function=RATES,
        dependencies=tuple(fn[1:] for fn in RATE_DEPENDENCIES), mutable=ranges,
        readback=ranges, instruction_limit=2500, allow_argument_writes=True,
    )
    text, terminator, _ = published.partition(b"\0")
    if not terminator or scratch.partition(b"\0")[0] != text:
        raise ProbeError("inconsistent rate publication")
    return {"effective_morale": morale, "rate_return": result, "rate_text": text.decode("ascii"),
            "parse_gender": struct.unpack("<i", gender)[0],
            "parse_plurality": struct.unpack("<i", plurality)[0]}
