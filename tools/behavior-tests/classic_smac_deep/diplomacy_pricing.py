"""Classic paired base mind-control and corner-market quotes in energy credits."""

import struct

from classic_smac.combat import (
    BASE_STRIDE, FACILITY_BIT, FACILITY_QUERY, FACTION_STRIDE, MAP_DIMENSIONS,
    MAP_FIXTURE, MAP_HALF_WIDTH, MAP_POINTER, PROTOTYPES, VEHICLES,
)
from classic_smac.runtime import IMAGE_BASE
from diplomacy_probe.pricing_original import (
    ALGORITHM, BASE_STATE, BUYER, FACILITIES, FORWARD, HUMANS, PLANS, REVERSE, TARGET,
)


FUNCTION = ("mind_control", 0x5B68D0, 0x5B6C9A)
DEPENDENCIES = (
    FACILITY_QUERY, FACILITY_BIT, ("vector_dist", 0x509FF0, 0x50A024),
    ("veh_at", 0x5D7FE0, 0x5D80EA),
    ("stack_fix (single player)", 0x5D04D0, 0x5D04ED),
    ("stack_check", 0x5D0C40, 0x5D1262),
    ("has_abil", 0x5D6310, 0x5D6330),
)
FUNCTIONS = (FUNCTION, *DEPENDENCIES)
BASES = 0x96F1B0
VEHICLE_STRIDE = 52
STACK_DISPATCH = 0x5D1264


def fixture(data, image):
    hq = data["hq"]
    has_remote_hq = hq is not None and hq != [0, 0]
    units = data["garrison"]
    target_base = bytearray(BASE_STRIDE)
    target_base[4:9] = bytes((TARGET, BUYER if data["former_buyer"] else TARGET,
                              data["population"], 0, int(data["stapled"])))
    struct.pack_into("<I", target_base, 0x30, BASE_STATE[data["state"]])
    for number in [FACILITIES[key] for key in data["facilities"]] + ([1] if hq == [0, 0] else []):
        target_base[0x8C + number // 8] |= 1 << (number % 8)
    fields = [(BASES, bytes(target_base))]
    if has_remote_hq:
        other = bytearray(BASE_STRIDE)
        struct.pack_into("<hhBBB", other, 0, *hq, TARGET, TARGET, 1)
        other[0x8C] = 1 << 1
        fields.append((BASES + BASE_STRIDE, bytes(other)))

    def integer(address, value):
        fields.append((address, struct.pack("<i", value)))

    integer(0x959FD4, 1 + has_remote_hq)
    integer(MAP_DIMENSIONS, 64)
    integer(MAP_DIMENSIONS + 4, 32)
    integer(MAP_HALF_WIDTH, 32)
    integer(0x9B8B14, int(data["flat_map"]))
    integer(MAP_POINTER, MAP_FIXTURE)
    integer(MAP_FIXTURE + 8, 1 | (2 if units else 0))
    integer(0x959FD0, len(units))
    integer(0x949308, 0)
    integer(0x959FF0, HUMANS[data["humans"]])
    buyer = BUYER * FACTION_STRIDE
    target = TARGET * FACTION_STRIDE
    integer(0x95D384 + buyer, data["buyer_mind_control_total"])
    integer(0x95D3C8 + target, data["target_credits"])
    integer(0x95F218 + target, data["target_market_cost"])
    integer(0x95D1B0 + target, data["target_difficulty"])
    integer(0x95D4AC + buyer, data["buyer_commerce_bonus"])
    integer(0x95D4AC + target, data["target_commerce_bonus"])
    integer(0x95D1C0 + buyer + TARGET * 4, FORWARD[data["relations"]])
    integer(0x95D1C0 + target + BUYER * 4, REVERSE[data["grievance"]])

    for index, unit in enumerate(units):
        prototype = index + 1
        vehicle = bytearray(VEHICLE_STRIDE)
        vehicle[0x0E] = TARGET
        struct.pack_into("<h", vehicle, 0x0A, prototype)
        following = index + 1 if index + 1 < len(units) else -1
        struct.pack_into("<hh", vehicle, 0x30, following, index - 1)
        fields.append((VEHICLES + index * VEHICLE_STRIDE, bytes(vehicle)))
        integer(PROTOTYPES + 32 + prototype * 52, 0x1000 if unit["encrypted"] else 0)
        fields.append((PROTOTYPES + 42 + prototype * 52, bytes([PLANS[unit["plan"]]])))
    # These are the pinned image's own two read-only stack_check jump-table entries.
    for slot in (2, 6):
        address = STACK_DISPATCH + 4 * slot
        offset = address - IMAGE_BASE
        fields.append((address, image[offset:offset + 4]))
    return fields


def observe(oracle, data):
    fields = fixture(data, oracle.image)
    result = {}
    for mode, key in enumerate(("mind_control", "corner_market")):
        result[key] = oracle.execute(
            ALGORITHM, (0, BUYER, mode), fields, function=FUNCTION,
            dependencies=tuple((start, end) for _, start, end in DEPENDENCIES),
            allow_argument_writes=True, instruction_limit=6000,
        )
    return result
