#!/usr/bin/env python3
"""Observe directed faction relationship fields in the pinned original executable."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

from original import FACTION_STRIDE, OriginalOracle, ProbeError, load_image
from protocol import ProtocolError, _fields, load_request, write_response


ALGORITHM = "diplomacy.relationship_flags.v1"
FUNCTIONS = {
    "query": ("has_treaty", 0x005002F0, 0x00500319),
    "set": ("set_treaty", 0x0055BB30, 0x0055BB98),
}
STATUS_BASE = 0x0096C9F8
COUNTER_BASE = 0x0096CA78
FACTIONS = range(1, 8)
TARGETS = range(8)
TABLE_FIELDS = ("status", "native_counter")
TABLE_ADDRESSES = (STATUS_BASE, COUNTER_BASE)


def bounded_integer(value, lower, upper, name):
    if type(value) is not int or not lower <= value <= upper:
        raise ProtocolError(f"{name} must be an integer in {lower}..{upper}")


def relationship(row):
    source, target = row["from"], row["to"]
    bounded_integer(source, 1, 7, "source faction")
    bounded_integer(target, 1, 7, "target faction")
    if source == target:
        raise ProtocolError("source and target factions must differ")
    return source, target


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported original diplomacy contract")
    data = case["input"]
    _fields(data, {"initial", "actions"})
    if not isinstance(data["initial"], list) or len(data["initial"]) > 42:
        raise ProtocolError("expected up to 42 initial directed relationships")
    seen = set()
    for row in data["initial"]:
        _fields(row, {"from", "to", *TABLE_FIELDS})
        key = relationship(row)
        if key in seen:
            raise ProtocolError("duplicate initial relationship")
        seen.add(key)
        bounded_integer(row["status"], 0, 0xFFFFFFFF, "status")
        bounded_integer(row["native_counter"], -(2**31), 2**31 - 1, "native counter")

    if not isinstance(data["actions"], list) or not 1 <= len(data["actions"]) <= 32:
        raise ProtocolError("expected 1..32 diplomacy actions")
    for action in data["actions"]:
        if not isinstance(action, dict) or action.get("kind") not in ("query", "set"):
            raise ProtocolError("expected query or set diplomacy action")
        fields = {"kind", "from", "to", "mask"}
        if action["kind"] == "set":
            fields.add("enabled")
        _fields(action, fields)
        relationship(action)
        bounded_integer(action["mask"], 0, 0xFFFFFFFF, "mask")
        if action["kind"] == "set" and type(action["enabled"]) is not bool:
            raise ProtocolError("enabled must be a boolean")
    return data


def fixture(initial):
    supplied = {(row["from"], row["to"]): row for row in initial}
    return tuple(
        (base + source * FACTION_STRIDE,
         struct.pack("<8I", *(supplied.get((source, target), {}).get(field, 0) & 0xFFFFFFFF
                              for target in TARGETS)))
        for source in FACTIONS
        for base, field in zip(TABLE_ADDRESSES, TABLE_FIELDS, strict=True)
    )


def changed_relationships(before, after):
    changes = []
    for index, source in enumerate(FACTIONS):
        statuses = struct.unpack("<8I", after[index * 2])
        counters = struct.unpack("<8i", after[index * 2 + 1])
        old_statuses = struct.unpack("<8I", before[index * 2])
        old_counters = struct.unpack("<8i", before[index * 2 + 1])
        for target in TARGETS:
            if (statuses[target], counters[target]) != (old_statuses[target], old_counters[target]):
                changes.append({"from": source, "to": target, "status": statuses[target],
                                "native_counter": counters[target]})
    return changes


def record_case(oracle, data):
    state = fixture(data["initial"])
    ranges = tuple((address, address + len(contents)) for address, contents in state)
    checkpoints = []
    for step, action in enumerate(data["actions"], start=1):
        mode = action["kind"]
        arguments = (action["from"], action["to"], action["mask"])
        if mode == "set":
            arguments += (int(action["enabled"]),)
        result, observed = oracle.execute(
            ALGORITHM, arguments, state, function=FUNCTIONS[mode], readback=ranges,
            mutable=ranges if mode == "set" else (),
        )
        changes = changed_relationships(tuple(contents for _, contents in state), observed)
        checkpoint = {"step": step, "changed_relationships": changes}
        if mode == "query":
            checkpoint["matched_mask"] = result & 0xFFFFFFFF
        checkpoints.append(checkpoint)
        state = tuple((address, contents)
                      for (address, _), contents in zip(state, observed, strict=True))
    return {"checkpoints": checkpoints}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    cases = load_request()["cases"]
    inputs = [validate_case(case) for case in cases]
    source_path = Path(__file__)
    oracle_path = source_path.with_name("original.py")
    oracle = OriginalOracle(load_image(args.exe))
    metadata = oracle.metadata()
    del metadata["function"], metadata["address"]
    metadata.update(
        contract=ALGORITHM,
        adapter_sha256=hashlib.sha256(source_path.read_bytes()).hexdigest(),
        oracle_sha256=hashlib.sha256(oracle_path.read_bytes()).hexdigest(),
        functions=[{"name": name, "entry": f"0x{start:08X}", "end": f"0x{end:08X}"}
                   for name, start, end in FUNCTIONS.values()],
        observation="Original query returns and exact post-action changes across all 56 initialized directed slots",
    )
    write_response(metadata, [
        {"id": case["id"], "status": "ok", "output": record_case(oracle, data)}
        for case, data in zip(cases, inputs, strict=True)
    ])


if __name__ == "__main__":
    try:
        main()
    except (ProbeError, ProtocolError, OSError) as error:
        print(f"original diplomacy adapter: {error}", file=sys.stderr)
        sys.exit(1)
