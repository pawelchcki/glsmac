"""Observe the original base mind-control and per-base corner-market quotes."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

from original import FACTION_STRIDE, IMAGE_BASE, OriginalOracle, ProbeError, load_image
from protocol import ProtocolError, _fields, load_request, write_response


ALGORITHM = "probe.base_mind_control_price.v1"
FUNCTION = ("mind_control", 0x0059EA80, 0x0059EE42)
DEPENDENCIES = (
    ("has_fac", 0x00421670, 0x004216E9),
    ("bitmask", 0x0050BA00, 0x0050BA27),
    ("abs", 0x00644F3A, 0x00644F45),
    ("vector_dist", 0x004F8090, 0x004F80CB),
    ("veh_at", 0x005BFE90, 0x005BFF9E),
    ("stack_fix (single player)", 0x005B8E10, 0x005B8E36),
    ("stack_check", 0x005B9580, 0x005B9BB8),
    ("has_abil", 0x005BF1F0, 0x005BF310),
)
BASES = 0x0097D040
BASE_STRIDE = 0x134
MAP_TILES = 0x00700000
VEHICLES = 0x00952828
VEHICLE_STRIDE = 0x34
STACK_DISPATCH = 0x005B9BB8
BUYER = 1
TARGET = 2
FACILITIES = {"creche": 2, "genejack": 22, "punishment": 23}
FORWARD = {"none": 0, "pact": 1, "treaty": 2, "pact_treaty": 3}
REVERSE = {"none": 0, "revenge": 0x20, "atrocity": 0x40000, "both": 0x40020}
BASE_STATE = {"normal": 0, "riots": 2, "golden_age": 4}
PLANS = {"offense": 0, "combat": 1, "defense": 2}
HUMANS = {"neither": 0, "buyer": 1 << BUYER, "target": 1 << TARGET,
          "both": (1 << BUYER) | (1 << TARGET)}
INTEGERS = {
    "population": (1, 127), "target_credits": (0, 4095), "target_market_cost": (0, 4095),
    "buyer_mind_control_total": (0, 127), "buyer_commerce_bonus": (0, 4),
    "target_commerce_bonus": (0, 4), "target_difficulty": (0, 5),
}


def bounded(value, low, high, field):
    if type(value) is not int or not low <= value <= high:
        raise ProtocolError(f"{field} must be an integer in {low}..{high}")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported pricing contract")
    data = case["input"]
    _fields(data, {*INTEGERS, "hq", "flat_map", "facilities", "stapled", "state",
                   "former_buyer", "relations", "grievance", "humans", "garrison"})
    for key, (low, high) in INTEGERS.items():
        bounded(data[key], low, high, key)
    for key, allowed in (("state", BASE_STATE), ("relations", FORWARD),
                         ("grievance", REVERSE), ("humans", HUMANS)):
        if not isinstance(data[key], str) or data[key] not in allowed:
            raise ProtocolError(f"unknown {key}")
    for key in ("flat_map", "stapled", "former_buyer"):
        if type(data[key]) is not bool:
            raise ProtocolError(f"{key} must be boolean")
    hq = data["hq"]
    if hq is not None:
        if not isinstance(hq, list) or len(hq) != 2:
            raise ProtocolError("hq must be null or a coordinate pair")
        bounded(hq[0], 0, 63, "hq x")
        bounded(hq[1], 0, 31, "hq y")
        if (hq[0] + hq[1]) % 2:
            raise ProtocolError("hq must be on the doubled-coordinate grid")
    facilities = data["facilities"]
    if (not isinstance(facilities, list)
            or any(not isinstance(f, str) or f not in FACILITIES for f in facilities)
            or len(set(facilities)) != len(facilities)):
        raise ProtocolError("facilities must be a list of distinct supported names")
    garrison = data["garrison"]
    if not isinstance(garrison, list) or len(garrison) > 4:
        raise ProtocolError("expected up to four garrison units")
    for unit in garrison:
        _fields(unit, {"plan", "encrypted"})
        if not isinstance(unit["plan"], str) or unit["plan"] not in PLANS:
            raise ProtocolError("unsupported garrison plan")
        if type(unit["encrypted"]) is not bool:
            raise ProtocolError("encrypted must be boolean")
    return data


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

    integer(0x009A64CC, 1 + has_remote_hq)
    integer(0x00949870, 64)
    integer(0x00949874, 32)
    integer(0x0068FAF0, 32)
    integer(0x0094988C, int(data["flat_map"]))
    integer(0x0094A30C, MAP_TILES)
    integer(MAP_TILES + 8, 1 | (2 if units else 0))
    integer(0x009A64C8, len(units))
    integer(0x0093F660, 0)
    integer(0x009A64E8, HUMANS[data["humans"]])
    buyer = BUYER * FACTION_STRIDE
    target = TARGET * FACTION_STRIDE
    integer(0x0096CBBC + buyer, data["buyer_mind_control_total"])
    integer(0x0096CC00 + target, data["target_credits"])
    integer(0x0096EA60 + target, data["target_market_cost"])
    integer(0x0096C9E8 + target, data["target_difficulty"])
    integer(0x0096CCE4 + buyer, data["buyer_commerce_bonus"])
    integer(0x0096CCE4 + target, data["target_commerce_bonus"])
    integer(0x0096C9F8 + buyer + TARGET * 4, FORWARD[data["relations"]])
    integer(0x0096C9F8 + target + BUYER * 4, REVERSE[data["grievance"]])

    for index, unit in enumerate(units):
        prototype = index + 1
        vehicle = bytearray(VEHICLE_STRIDE)
        vehicle[0x0E] = TARGET
        struct.pack_into("<h", vehicle, 0x0A, prototype)
        following = index + 1 if index + 1 < len(units) else -1
        struct.pack_into("<hh", vehicle, 0x30, following, index - 1)
        fields.append((VEHICLES + index * VEHICLE_STRIDE, bytes(vehicle)))
        integer(0x009AB888 + prototype * 52, 0x1000 if unit["encrypted"] else 0)
        fields.append((0x009AB892 + prototype * 52, bytes([PLANS[unit["plan"]]])))
    # These are the pinned image's own two read-only stack_check jump-table entries.
    for slot in (2, 6):
        address = STACK_DISPATCH + 4 * slot
        offset = address - IMAGE_BASE
        fields.append((address, image[offset:offset + 4]))
    return fields


def record_case(oracle, data):
    fields = fixture(data, oracle.image)
    result = {}
    for mode, key in enumerate(("mind_control", "corner_market")):
        result[key] = oracle.execute(
            ALGORITHM, (0, BUYER, mode), fields, function=FUNCTION,
            dependencies=tuple((start, end) for _, start, end in DEPENDENCIES),
            allow_argument_writes=True, instruction_limit=6000,
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    cases = load_request()["cases"]
    inputs = [validate_case(case) for case in cases]
    oracle = OriginalOracle(load_image(args.exe))
    import pefile
    metadata = oracle.metadata()
    del metadata["function"], metadata["address"]
    here = Path(__file__)
    metadata.update(
        contract=ALGORITHM, pefile_version=pefile.__version__,
        adapter_sha256=hashlib.sha256(here.read_bytes()).hexdigest(),
        oracle_sha256=hashlib.sha256((here.parents[1] / "original.py").read_bytes()).hexdigest(),
        functions=[{"name": name, "entry": f"0x{start:08X}", "end": f"0x{end:08X}"}
                   for name, start, end in (FUNCTION, *DEPENDENCIES)],
    )
    write_response(metadata, [
        {"id": case["id"], "status": "ok", "output": record_case(oracle, data)}
        for case, data in zip(cases, inputs, strict=True)
    ])


if __name__ == "__main__":
    try:
        main()
    except (ProtocolError, ProbeError, OSError) as exc:
        sys.exit(f"original base pricing adapter: {exc}")
