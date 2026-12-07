#!/usr/bin/env python3
"""Read stock social-rule inputs locally and execute the three original helpers."""
import argparse
import hashlib
import itertools
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from original import FACTION_STRIDE, OriginalOracle, ProbeError, load_image
from protocol import ProtocolError, load_request, write_response

ALGORITHM = "economy.stock_social_ratings_and_upheaval.v1"
RATINGS = ("economy", "effic", "support", "talent", "morale", "police", "growth",
           "planet", "probe", "industry", "research")
ASSET_HASHES = {
    "alphax.txt": "bb01e3ac23793da0a46713f4851d65e63b599c24aef8300ffe45e7e57b332c42",
    "GAIANS.TXT": "6c25fe3492f83a9ac3a8da7c7e2ddc0a62134c46e244f8872e1e9067b2564cf2",
    "HIVE.TXT": "7b00d22b632aba0c61c4f85520278743ec170086f6970a2275159a9ec5cbfbba",
    "UNIV.TXT": "c24b19d31e33343c8c4b1890b555dd071e2e2933f76fa747d9d41a32cfc8692d",
    "MORGAN.TXT": "35342313a8112db4692bcba87d63311aaaa6379ed866f0e3817b6fc15eb2c9ea",
    "SPARTANS.TXT": "0b3c264cb177682dbe71cd30b074e5c142b032256993d375106d8efdbae4b361",
    "BELIEVE.TXT": "fa788143fc33cb05fe4f0584cbaa191d9efaa555b960cafc9f3c6aaf6c51e483",
    "PEACE.TXT": "59ab1affd288805da2aff9583e7aa94e3ca999f50c1056157e88d8548d3430a9",
    "cyborg.txt": "ab0071c06202ce5b9b92ebf6aeac3661e9c928923ca3e77c2d2438712c7850bd",
    "pirates.txt": "9c2e5db6ee90f442245f4c4ce845d335430e724efc8abd6ae29162e73959ebe7",
    "drone.txt": "24ae63bf2293feaecb77ab857026529bda73931d93780d76ea826171f3569545",
    "angels.txt": "25c5677381a6f0cbea4634b61eafb9f5b14e427d9889224d234113ab6199192d",
    "fungboy.txt": "9ae31cfd5d71ca2e2da946f13893b24f041cbcc5aecbae4cedf1f9b35338f007",
    "caretake.txt": "c0eb19f010d4b6cc4d1c1cd1cf7c08efee1c9f2a0380b9ff05ae40d37c082feb",
    "usurper.txt": "d93e43a37970c5199682a9ca02653a7701f9ced7a730fb2568f43253258c3976",
}
ROSTERS = (("gaians", "hive", "univ", "morgan", "spartans", "believe", "peace"),
           ("cyborg", "pirates", "drone", "angels", "fungboy", "caretake", "usurper"))
MODIFIERS = ("compute_faction_modifiers", 0x5B0D70, 0x5B0DF3)
CALCULATE = ("social_calc", 0x5B4210, 0x5B44C9)
UPHEAVAL = ("social_upheaval", 0x5B4550, 0x5B45F8)
TEMPLE = ("has_temple", 0x5BF130, 0x5BF1EE)
MODEL_BUFFER = 0x9F0000
RATING_BUFFER = 0x9F0100
EMPTY_MAP = 0x9F1000


def ints(*values):
    return struct.pack("<" + "i" * len(values), *values)


def validate(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unknown social engineering contract")
    d = case["input"]
    if set(d) != {"faction", "current", "proposed", "human", "difficulty"}:
        raise ProtocolError("invalid social engineering input fields")
    if not any(d["faction"] in roster for roster in ROSTERS):
        raise ProtocolError("unrecognized stock faction")
    for key in ("current", "proposed"):
        models = d[key]
        if (type(models) is not list or len(models) != 4
                or any(type(i) is not int or not 0 <= i <= 3 for i in models)):
            raise ProtocolError(f"{key} must have four model indices in 0..3")
    if type(d["human"]) is not bool:
        raise ProtocolError("human must be boolean")
    if type(d["difficulty"]) is not int or not 0 <= d["difficulty"] <= 5:
        raise ProtocolError("difficulty must be an integer in 0..5")


def read_inputs(directory):
    sources = {}
    for filename, digest in ASSET_HASHES.items():
        raw = (directory / filename).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ProbeError(f"unrecognized stock rules file: {filename}")
        sources[Path(filename).stem.lower()] = raw.decode("latin1").splitlines()
    return sources


def fields(line):
    return [word.strip().lower() for word in line.split(",") if word.strip()]


def signed_rating(token):
    match = re.fullmatch(r"([+]+|[-]+)([a-z]+)", token)
    if not match or match[2] not in RATINGS:
        raise ProbeError(f"unknown social effect: {token}")
    return RATINGS.index(match[2]), match[1].count("+") - match[1].count("-")


def stock_fixtures(directory):
    sources = read_inputs(directory)
    lines = sources["alphax"]
    start = lines.index("#SOCIO") + 1
    if tuple(fields(lines[start])) != RATINGS:
        raise ProbeError("unexpected stock effect order")
    policy_table = bytearray(4 * 212)
    models = {}
    for category, model in itertools.product(range(4), repeat=2):
        name, _, *effects = fields(lines[start + 3 + 4 * category + model])
        models[name] = (category, model)
        for token in effects:
            rating, value = signed_rating(token)
            struct.pack_into("<i", policy_table, 212 * category + 36 + 44 * model + 4 * rating, value)

    factions = {}
    for roster in ROSTERS:
        for slot, faction in enumerate(roster, 1):
            lines = sources[faction]
            row = fields(lines[lines.index("#" + faction.upper()) + 2])
            bonuses = []
            flags = 0
            for key, value in zip(row[::2], row[1::2], strict=True):
                if key == "social":
                    bonuses.append((3, *signed_rating(value)))
                elif key == "immunity":
                    bonuses.append((4, RATINGS.index(value), 0))
                elif key == "impunity":
                    bonuses.append((5, *models[value]))
                elif key == "alien":
                    flags |= 0x80
            # Only social modifiers and the alien flag survive into this fixture.
            buffer = bytearray(104)
            struct.pack_into("<ii", buffer, 0, flags, len(bonuses))
            for i, bonus in enumerate(bonuses):
                for column, value in enumerate(bonus):
                    struct.pack_into("<i", buffer, 8 + 32 * column + 4 * i, value)
            factions[faction] = (slot, (0x946F58 + 1436 * slot, bytes(buffer)))
    return (0x94B000, bytes(policy_table)), factions


def observe(oracle, data, policy_table, factions):
    slot, faction_fixture = factions[data["faction"]]
    offset = slot * FACTION_STRIDE
    innate_address = 0x96CCB0 + offset
    innate_span = ((innate_address, innate_address + 44),)
    _, (innate,) = oracle.execute(
        ALGORITHM, (slot,), (faction_fixture, (innate_address, bytes(44))),
        function=MODIFIERS, mutable=innate_span, readback=innate_span, timeout_microseconds=500000)

    proposed = (MODEL_BUFFER, ints(*data["proposed"]))
    # Two synthetic rows with one blank tile each. The four project locations
    # are unbuilt. The original temple lookup still visits the real map fixture.
    rating_fixture = (
        faction_fixture, policy_table, proposed, (innate_address, innate),
        (RATING_BUFFER, bytes(44)), (0x9A6548, ints(-1)), (0x9A6570, ints(-1)),
        (0x9A6574, ints(-1)), (0x9A6568, ints(-1)), (0x949870, ints(2, 2)),
        (0x68FAF0, ints(1)), (0x94A30C, ints(EMPTY_MAP)), (EMPTY_MAP, bytes(2 * 44)),
    )
    output_span = ((RATING_BUFFER, RATING_BUFFER + 44),)
    _, (ratings,) = oracle.execute(
        ALGORITHM, (MODEL_BUFFER, RATING_BUFFER, slot, 0, 0), rating_fixture,
        function=CALCULATE, dependencies=(TEMPLE[1:],), mutable=output_span,
        readback=output_span, instruction_limit=6000, timeout_microseconds=500000)

    cost_fixture = (faction_fixture, proposed, (0x96CC18 + offset, ints(*data["current"])),
                    (0x96C9E8 + offset, ints(data["difficulty"])),
                    (0x9A64E8, bytes([1 << slot if data["human"] else 0])))
    cost = oracle.execute(ALGORITHM, (slot, MODEL_BUFFER), cost_fixture, function=UPHEAVAL,
                          allow_argument_writes=True, timeout_microseconds=500000)
    return {"ratings": dict(zip(RATINGS, struct.unpack("<11i", ratings))),
            "innate_ratings": dict(zip(RATINGS, struct.unpack("<11i", innate))),
            "upheaval_credits": cost}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        validate(case)
    oracle = OriginalOracle(load_image(args.exe))
    policy_table, factions = stock_fixtures(args.exe.parent)
    results = [{"id": c["id"], "status": "ok",
                "output": observe(oracle, c["input"], policy_table, factions)} for c in cases]
    metadata = oracle.metadata()
    del metadata["function"], metadata["address"]
    metadata.update(name="smacx-original-stock-social", contract=ALGORITHM, sources=ASSET_HASHES,
                    adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    functions=[{"name": name, "address": hex(start), "end": hex(end)}
                               for name, start, end in (MODIFIERS, CALCULATE, UPHEAVAL, TEMPLE)])
    write_response(metadata, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProbeError, ProtocolError) as error:
        sys.exit(f"Original social engineering: {error}")
