"""Measure original production-claim, retool, maintenance and prototype predicates."""

import argparse
import hashlib
from pathlib import Path
import platform
import struct
import sys

from ai_strategy import production_world, world
from ai_strategy.production_world import BUILD
import original
import protocol
import unicorn_runtime

from ai_mapgen.runner import boolean, fields, integer
from original import EXPANSION_ENABLED, FACTION_STRIDE, OriginalOracle
from protocol import ProtocolError


MAKING = "ai.production_retool_class.v1"
MAINT = "ai.production_facility_upkeep.v1"
WANTS = "ai.production_wants_prototype.v1"
CLAIM = "ai.production_claimed.v1"
PRIORITIES = ("explore", "discover", "build", "conquer")
FUNCTIONS = {
    BUILD: ("base_build", production_world.ENTRY, 0x4FFFB8),
    CLAIM: ("base_claimed", 0x4F8110, 0x4F8195),
    MAKING: ("base_making", 0x4E4700, 0x4E4802),
    MAINT: ("fac_maint", 0x4F6510, 0x4F65E7),
    WANTS: ("wants_prototype", 0x5BE100, 0x5BE29D),
}
BITFIELD = ("facility bitfield", 0x50BA00, 0x50BA27)
REACTOR = ("best_reactor", 0x57EFA0, 0x57EFE2)
TECH = ("has_tech", 0x5B9F20, 0x5B9F89)
ARMOR = ("armor_val", 0x57D480, 0x57D50D)
PSI = ("psi_factor", 0x501500, 0x5015AB)
DEPENDENCIES = {CLAIM: (), MAKING: (BITFIELD,), MAINT: (REACTOR, TECH), WANTS: (ARMOR, PSI)}
UNIT_FIELDS = ("flags", "plan", "triad", "speed", "mode", "offense", "armor")
MFACTION_STRIDE = 1436


def bounded_list(data, key, limit):
    rows = data[key]
    if not isinstance(rows, list) or len(rows) > limit:
        raise ProtocolError(f"{key} must be a list with at most {limit} entries")
    return rows


def unique_slots(values, low, high, name):
    for value in values:
        integer(value, low, high, name)
    if len(set(values)) != len(values):
        raise ProtocolError(f"duplicate {name}")


def validate_case(case):
    algorithm, data = case["algorithm"], case["input"]
    if algorithm == BUILD:
        production_world.validate(data)
    elif algorithm == CLAIM:
        fields(data, ("item", "score", "priorities"))
        integer(data["item"], -106, 511, "item")
        integer(data["score"], -2**31, 2**31 - 1, "score")
        fields(data["priorities"], PRIORITIES)
        for row in data["priorities"].values():
            fields(row, ("active", "item", "score"))
            boolean(row["active"], "active")
            integer(row["item"], -106, 511, "recommended item")
            integer(row["score"], -2**31, 2**31 - 1, "recommendation score")
    elif algorithm == MAKING:
        fields(data, ("base", "item", "queued", "strictness", "installed"))
        integer(data["base"], 0, 7, "base")
        integer(data["strictness"], 0, 3, "strictness")
        for key in ("item", "queued"):
            integer(data[key], -106, 511, key)
        unique_slots(bounded_list(data, "installed", 64), 1, 64, "installed facility")
    elif algorithm == MAINT:
        fields(data, ("faction", "facility", "nominal_fee", "prerequisite", "bonuses",
                      "difficulty", "known_techs"))
        integer(data["faction"], 1, 7, "faction")
        integer(data["facility"], 1, 41, "facility")
        integer(data["nominal_fee"], 0, 32, "nominal_fee")
        integer(data["prerequisite"], -2, 88, "prerequisite")
        integer(data["difficulty"], 0, 5, "difficulty")
        unique_slots(bounded_list(data, "known_techs", 89), 0, 88, "known tech")
        for row in bounded_list(data, "bonuses", 8):
            fields(row, ("kind", "facility"))
            integer(row["kind"], 0, 18, "bonus kind")
            integer(row["facility"], 1, 41, "bonus facility")
    elif algorithm == WANTS:
        fields(data, ("faction", "design_slot", "design", "alternatives", "armor_defenses"))
        integer(data["faction"], 1, 7, "faction")
        integer(data["design_slot"], 0, 63, "design slot")
        defenses = bounded_list(data, "armor_defenses", 14)
        if not defenses:
            raise ProtocolError("empty armor table")
        for defense in defenses:
            integer(defense, -1, 127, "armor defense")
        alternatives = bounded_list(data, "alternatives", 3)
        for row in alternatives:
            fields(row, ("slot", *UNIT_FIELDS))
        fields(data["design"], UNIT_FIELDS)
        unique_slots([row["slot"] for row in alternatives], 0, 63, "alternative slot")
        for row in (data["design"], *alternatives):
            for key, low, high in (("flags", 0, 65535), ("plan", -2, 14), ("triad", 0, 2),
                                   ("speed", 0, 255), ("mode", 0, 14), ("offense", -1, 127),
                                   ("armor", 0, len(defenses) - 1)):
                integer(row[key], low, high, key)
    else:
        raise ProtocolError("unsupported production helper")


def i32(value):
    return struct.pack("<i", value)


def claim_fixture(data):
    rows = [data["priorities"][name] for name in PRIORITIES]
    args = (data["item"], data["score"], *(row["active"] for row in rows))
    return args, [(0x90EA44, struct.pack("<4i", *(row["item"] for row in rows))),
                  (0x90EA54, struct.pack("<4i", *(row["score"] for row in rows)))]


def retool_fixture(data):
    base = 0x97D040 + 308 * data["base"]
    installed = bytearray(12)
    for facility in data["installed"]:
        installed[facility // 8] |= 1 << (facility % 8)
    return ((data["item"], data["base"]),
            [(0x949828, i32(data["strictness"])), (base + 80, i32(data["queued"])),
             (base + 140, bytes(installed))])


def maintenance_fixture(data):
    faction = data["faction"]
    # Initialize the separate eight-element bonus columns and the selected rule rows.
    bonuses = bytearray(68)
    struct.pack_into("<i", bonuses, 0, len(data["bonuses"]))
    rules = bytearray(42 * 48)
    slot = data["facility"]
    struct.pack_into("<ii", rules, slot * 48 + 16, data["nominal_fee"], data["prerequisite"])
    for index, row in enumerate(data["bonuses"]):
        struct.pack_into("<i", bonuses, 4 + 4 * index, row["kind"])
        struct.pack_into("<i", bonuses, 36 + 4 * index, row["facility"])
        if row["facility"] != slot:
            struct.pack_into("<i", rules, row["facility"] * 48 + 20, -1)
    reactors = bytearray(4 * 12)
    for index, tech in enumerate((-1, 0, 1, 2)):
        struct.pack_into("<h", reactors, 12 * index + 8, tech)
    active_techs = {0, 1, 2, data["prerequisite"]} - {-1, -2}
    tech_rows = [{"id": t, "owners": (1 << faction) if t in data["known_techs"] else 0,
                  "prerequisites": [-1, -1]} for t in sorted(active_techs)]
    return ((slot, faction),
            [(0x946F5C + faction * MFACTION_STRIDE, bytes(bonuses)),
             (0x9A4B68, bytes(rules)), (0x96C9E8 + faction * FACTION_STRIDE, i32(data["difficulty"])),
             (0x9527F8, bytes(reactors)), *OriginalOracle.technology_fixture(tech_rows)])


def prototype_fixture(data):
    faction = data["faction"]
    catalog = bytearray(64 * 52)
    shared = bytearray(52)
    chassis = bytearray(4 * 144)
    weapons = bytearray(4 * 16)
    armor = bytearray(14 * 16)
    for index, defense in enumerate(data["armor_defenses"]):
        struct.pack_into("<b", armor, 16 * index + 8, defense)
    for index, row in enumerate((data["design"], *data["alternatives"])):
        offset = row.get("slot", 0) * 52
        table = shared if index == 0 else catalog
        struct.pack_into("<BBB", table, offset + 36, index, index, row["armor"])
        struct.pack_into("<b", table, offset + 42, row["plan"])
        struct.pack_into("<H", table, offset + 48, row["flags"])
        struct.pack_into("<BB", chassis, index * 144 + 72, row["speed"], row["triad"])
        struct.pack_into("<bxB", weapons, index * 16 + 8, row["offense"], row["mode"])
    return ((data["design_slot"], faction),
            [(0x9AB868 + 52 * data["design_slot"], bytes(shared)),
             (0x9AB868 + 64 * 52 * faction, bytes(catalog)), (0x94A330, bytes(chassis)),
             (0x94AE60, bytes(weapons)), (0x94F278, bytes(armor)), (EXPANSION_ENABLED, i32(1)),
             (0x96D20C + faction * FACTION_STRIDE, i32(2)), (0x9497A8, i32(1)), (0x94979C, i32(1)),
             (0x946F4C + faction * MFACTION_STRIDE, i32(0)), (0x9A6538, i32(-1))])


def record_case(oracle, algorithm, data):
    build, label = {
        CLAIM: (claim_fixture, "claimed"),
        MAKING: (retool_fixture, "retool_class"),
        MAINT: (maintenance_fixture, "energy_credits"),
        WANTS: (prototype_fixture, "wanted"),
    }[algorithm]
    args, fixture = build(data)
    result = oracle.execute(algorithm, args, fixture, function=FUNCTIONS[algorithm],
                            dependencies=[dep[1:] for dep in DEPENDENCIES[algorithm]],
                            allow_argument_writes=(algorithm == MAKING),
                            instruction_limit=5000, timeout_microseconds=500000)
    return {label: result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    exe = parser.parse_args().exe
    try:
        cases = protocol.load_request()["cases"]
        for case in cases:
            validate_case(case)
        oracle = OriginalOracle(original.load_image(exe))
        runtime = None
        if any(case["algorithm"] == BUILD for case in cases):
            runtime = unicorn_runtime.UnicornRuntime(exe, edition="alien-crossfire")
            world.baseline(runtime)
            production_world.rules(runtime)
        rows = []
        for case in cases:
            try:
                if case["algorithm"] == BUILD:
                    output = production_world.observe(runtime, case["input"])
                else:
                    output = record_case(oracle, case["algorithm"], case["input"])
            except (original.ProbeError, unicorn_runtime.ProbeError) as exc:
                raise original.ProbeError(f"{case['id']}: {exc}") from exc
            rows.append(dict(id=case["id"], status="ok", output=output))

        from ai_mapgen import runner
        import pefile
        metadata = oracle.metadata()
        del metadata["function"], metadata["address"]
        modules = (__file__, original.__file__, runner.__file__, world.__file__,
                   production_world.__file__, unicorn_runtime.__file__, protocol.__file__)
        functions = (*FUNCTIONS.values(), BITFIELD, REACTOR, TECH, ARMOR, PSI)
        metadata.update(
            adapter_version=2, pefile_version=pefile.__version__, python_version=platform.python_version(),
            functions=[{"name": name, "address": f"0x{start:08X}", "end": f"0x{end:08X}"}
                       for name, start, end in functions],
            source_sha256={Path(p).name: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in modules},
        )
        protocol.write_response(metadata, rows)
    except (OSError, ProtocolError, original.ProbeError, unicorn_runtime.ProbeError) as exc:
        sys.exit(f"original adapter: {exc}")


if __name__ == "__main__":
    main()
