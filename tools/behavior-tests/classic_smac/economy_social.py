"""Stock policy and faction inputs for the three Classic social helpers."""

from functools import lru_cache
import hashlib
from itertools import product
from pathlib import Path
import struct

from economy.economy_social_original import ASSET_HASHES, RATINGS, ROSTERS, fields, ints, signed_rating
from original import ProbeError

FACTIONS = ROSTERS[0]
SOURCES = {"alpha.txt": "38399e1d0b967455a9146b1c468b9ec9decda43dd168afd8c3c23e0f46e357d4",
           **{name.upper() + ".TXT": ASSET_HASHES[name.upper() + ".TXT"] for name in FACTIONS}}
MODIFIERS = ("compute_faction_modifiers", 0x5C85C0, 0x5C8644)
CALCULATE = ("social_calc", 0x5CB9A0, 0x5CBC40)
TEMPLE = ("has_temple", 0x5D6250, 0x5D630C)
UPHEAVAL = ("social_upheaval", 0x5CBCC0, 0x5CBD50)
FUNCTIONS = (MODIFIERS, CALCULATE, TEMPLE, UPHEAVAL)
MODEL, RESULT, TILES = 0x9F0000, 0x9F0100, 0x9F1000
FACTION_STRIDE = 0x20BC
PROFILE_STRIDE = 1436


@lru_cache(maxsize=1)
def stock_inputs(directory):
    sources = {}
    for filename, digest in SOURCES.items():
        raw = (directory / filename).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ProbeError(f"unrecognized stock rules file: {filename}")
        sources[Path(filename).stem.lower()] = raw.decode("latin1").splitlines()

    lines = sources["alpha"]
    start = lines.index("#SOCIO") + 1
    if tuple(fields(lines[start])) != RATINGS:
        raise ProbeError("unexpected stock rating order")
    policies = bytearray(4 * 212)
    for category, model in product(range(4), repeat=2):
        for token in fields(lines[start + 3 + category * 4 + model])[2:]:
            index, value = signed_rating(token)
            struct.pack_into("<i", policies, category * 212 + model * 44 + 4 * index, value)

    factions = {}
    for slot, faction in enumerate(FACTIONS, 1):
        lines = sources[faction]
        row = fields(lines[lines.index("#" + faction.upper()) + 2])
        bonuses = []
        for key, value in zip(row[::2], row[1::2], strict=True):
            if key == "social":
                bonuses.append((3, *signed_rating(value)))
            elif key == "immunity":
                bonuses.append((4, RATINGS.index(value), 0))
        data = bytearray(100)
        struct.pack_into("<i", data, 0, len(bonuses))
        for i, bonus in enumerate(bonuses):
            for column, value in enumerate(bonus):
                struct.pack_into("<i", data, 4 + column * 32 + 4 * i, value)
        factions[faction] = (slot, (0x95A9D4 + PROFILE_STRIDE * slot, bytes(data)))
    return (0x96DEF4, bytes(policies)), factions


def observe(oracle, algorithm, data):
    policies, factions = stock_inputs(oracle.exe_path.parent)
    slot, faction_data = factions[data["faction"]]
    offset = slot * FACTION_STRIDE
    address = 0x95D478 + offset
    span = ((address, address + 44),)
    _, (innate,) = oracle.execute(
        algorithm, (slot,), (faction_data, (address, bytes(44))),
        function=MODIFIERS, mutable=span, readback=span, timeout_microseconds=500000)

    proposed = (MODEL, ints(*data["proposed"]))
    output = ((RESULT, RESULT + 44),)
    fixture = (
        faction_data, proposed, policies, (address, innate), (RESULT, bytes(44)),
        (0x95A050, ints(-1)), (0x95A070, ints(-1)), (0x95A078, ints(-1)), (0x95A07C, ints(-1)),
        (0x9B8AF8, ints(2, 2)), (0x6AEF44, ints(1)), (0x9B9594, ints(TILES)), (TILES, bytes(2 * 44)),
    )
    _, (ratings,) = oracle.execute(
        algorithm, (MODEL, RESULT, slot, 0, 0), fixture, function=CALCULATE,
        mutable=output, readback=output, dependencies=(TEMPLE[1:],),
        allow_argument_writes=True, instruction_limit=6000, timeout_microseconds=500000)
    price_fixture = (proposed, (0x95D3E0 + offset, ints(*data["current"])),
                     (0x95D1B0 + offset, ints(data["difficulty"])),
                     (0x959FF0, bytes([1 << slot if data["human"] else 0])))
    cost = oracle.execute(algorithm, (slot, MODEL), price_fixture, function=UPHEAVAL,
                          allow_argument_writes=True, timeout_microseconds=500000)
    return {"ratings": dict(zip(RATINGS, struct.unpack("<11i", ratings))),
            "innate_ratings": dict(zip(RATINGS, struct.unpack("<11i", innate))),
            "upheaval_credits": cost}
