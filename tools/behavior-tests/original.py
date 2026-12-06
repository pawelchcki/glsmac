#!/usr/bin/env python3
"""Run narrow behavior probes against a caller-supplied original SMACX binary.

This does not start Windows or the game's entry point. Each case executes the
original x86 function in a fresh, bounded Unicorn instance. No game bytes are
stored by this adapter, and no translated implementation supplies its answers.

Address/build provenance (checked against the pinned executable's disassembly):
https://github.com/induktio/thinker/blob/c633f0b801bdf065a0a81450c685f66e97962c16/Technical.md
https://github.com/induktio/thinker/blob/c633f0b801bdf065a0a81450c685f66e97962c16/src/engine.cpp
https://github.com/b-casey/OpenSMACX/blob/2f7f4e24faddbaa5b97ee76d5e3dccfd855e4a8c/src/map.cpp

Public fixture contracts are specified in contracts.md. Only the legacy
same-row contract converts original x_dist coordinate units to tile steps.
The vector helpers return their original integer scores, and the technology
helpers return their original categories or predicates.
"""

import argparse
import hashlib
import struct
import sys
from pathlib import Path

from protocol import ProtocolError, load_request, validate_distance_input, write_response


EXECUTABLE_SHA256 = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
EXECUTABLE_SIZE = 3_084_288
IMAGE_BASE = 0x00400000
IMAGE_SIZE = 0x0060C000
X_DIST = 0x00579790
ABS = 0x00644F3A
ALLOWED_CODE = ((X_DIST, 0x005797C7), (ABS, 0x00644F45))
MAP_WIDTH = 0x00949870
MAP_HALF_WIDTH = 0x0068FAF0
MAP_FLAGS = 0x0094988C
STACK_BASE = 0x01000000
STACK_SIZE = 0x00010000
RETURN_ADDRESS = 0x02000000
PAGE_SIZE = 0x1000
MAX_INSTRUCTIONS = 1_000
TIMEOUT_MICROSECONDS = 50_000
ALGORITHM = "map.same_row_distance.v1"
VECTOR_DISTANCE = "map.vector_distance.v1"
RAW_VECTOR_DISTANCE = "map.raw_vector_distance.v1"
HAS_TECH = "technology.has_tech.v1"
TECH_CATEGORY = "technology.category.v1"
TECH_AVAILABLE = "technology.available.v1"
TECH_PREREQUISITE = "technology.prerequisite.v1"
HUMAN_MINERAL_FACTOR = "economy.human_mineral_factor.v1"
HUMAN_NUTRIENT_FACTOR = "economy.human_nutrient_factor.v1"
CUSTOM_NUTRIENT_FACTOR = "economy.custom_map_nutrient_factor.v1"
CUSTOM_MINERAL_FACTOR = "economy.custom_map_mineral_factor.v1"
BASIC_SWITCH_LOSS = "economy.basic_production_switch_loss.v1"
BASE_SQUARE_RESOURCES = "economy.base_square_resources.v1"
PROTOTYPE_BASE_COST = "unit.prototype_base_cost.v1"
BASE_RESOURCE_FUNCTIONS = {
    "NUTRIENTS": ("crop_yield (base square)", 0x004E6E50, 0x004E7306),
    "MINERALS": ("mine_yield (base square)", 0x004E7310, 0x004E7748),
    "ENERGY": ("energy_yield (base square)", 0x004E7750, 0x004E7DA3),
}
BASE_RESOURCE_DEPENDENCIES = ((0x00592030, 0x00592135), (0x0050BA00, 0x0050BA27))
BASE_RESOURCE_CACHE = 0x0090E914
HUMAN_FACTIONS = 0x009A64E8
MINERAL_RULE_FACTOR = 0x00949750
MAP_SIZE_LEVEL = 0x0094A2A0
FACTION_INDUSTRY = 0x0096CC44
FACTION_STRIDE = 0x20CC
TECH_TABLE = 0x0094F358
TECH_STRIDE = 44
TECH_OWNERS = 0x009A6670
EXPANSION_ENABLED = 0x009A6488
FUNCTIONS = {
    BASIC_SWITCH_LOSS: ("base_lose_minerals (human/basic, default retool rules)", 0x004E4810, 0x004E48B0),
    HUMAN_NUTRIENT_FACTOR: ("cost_factor (human/nutrient, no base)", 0x004E4430, 0x004E46C2),
    CUSTOM_NUTRIENT_FACTOR: ("cost_factor (human/nutrient, custom kind 99, no base)", 0x004E4430, 0x004E46C2),
    CUSTOM_MINERAL_FACTOR: ("cost_factor (human/mineral, custom kind 99, no base)", 0x004E4430, 0x004E45B3),
    PROTOTYPE_BASE_COST: ("proto_cost (no abilities)", 0x005A5A60, 0x005A5CE1),
    BASE_SQUARE_RESOURCES: BASE_RESOURCE_FUNCTIONS["NUTRIENTS"],
    ALGORITHM: ("x_dist", X_DIST, 0x005797C7),
    VECTOR_DISTANCE: ("vector_dist_2", 0x005A5910, 0x005A5987),
    RAW_VECTOR_DISTANCE: ("vector_dist", 0x004F8090, 0x004F80CB),
    HAS_TECH: ("has_tech", 0x005B9F20, 0x005B9F89),
    TECH_CATEGORY: ("tech_category", 0x005B9FE0, 0x005BA02C),
    TECH_AVAILABLE: ("tech_avail", 0x005BAC20, 0x005BADBF),
    TECH_PREREQUISITE: ("tech_is_preq", 0x005BCB60, 0x005BCBDB),
    HUMAN_MINERAL_FACTOR: ("cost_factor (human/mineral, no base)", 0x004E4430, 0x004E45B3),
}


def _fields(values, names):
    if not isinstance(values, dict) or set(values) != set(names):
        raise ProtocolError(f"expected fields {sorted(names)}")


def _integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ProtocolError(f"{name} must be an integer in {low}..{high}")


def _prerequisites(values):
    if not isinstance(values, list) or len(values) != 2:
        raise ProtocolError("prerequisites must contain exactly two integers")
    for value in values:
        _integer(value, -2, 88, "prerequisite")


def _technology_rows(rows):
    if not isinstance(rows, list) or len(rows) > 89:
        raise ProtocolError("technologies must be a list with at most 89 rows")
    ids = set()
    for row in rows:
        _fields(row, {"id", "prerequisites", "owners"})
        _integer(row["id"], 0, 88, "technology id")
        if row["id"] in ids:
            raise ProtocolError("duplicate technology row")
        ids.add(row["id"])
        _prerequisites(row["prerequisites"])
        _integer(row["owners"], 0, 255, "owners")


def validate_input(algorithm, values):
    """Validate public fixture contracts, without computing original results."""
    if algorithm == ALGORITHM:
        validate_distance_input(values)
    elif algorithm == VECTOR_DISTANCE:
        _fields(values, {"width", "height", "flat", "x1", "y1", "x2", "y2"})
        _integer(values["width"], 4, 4096, "width")
        _integer(values["height"], 2, 4096, "height")
        if values["width"] % 2 or type(values["flat"]) is not bool:
            raise ProtocolError("width must be even and flat must be boolean")
        for suffix in ("1", "2"):
            x, y = values["x" + suffix], values["y" + suffix]
            _integer(x, 0, values["width"] - 1, "x coordinate")
            _integer(y, 0, values["height"] - 1, "y coordinate")
            if x % 2 != y % 2:
                raise ProtocolError("coordinates must have valid tile parity")
    elif algorithm == RAW_VECTOR_DISTANCE:
        _fields(values, {"dx", "dy"})
        for name in ("dx", "dy"):
            _integer(values[name], -4095, 4095, name)
    elif algorithm == HAS_TECH:
        _fields(values, {"tech_id", "faction_id", "prerequisites", "owners"})
        _integer(values["tech_id"], -2, 89, "tech_id")
        _integer(values["faction_id"], 0, 7, "faction_id")
        _prerequisites(values["prerequisites"])
        _integer(values["owners"], 0, 255, "owners")
    elif algorithm == TECH_CATEGORY:
        _fields(values, {"weights"})
        if not isinstance(values["weights"], list) or len(values["weights"]) != 4:
            raise ProtocolError("weights must contain exactly four integers")
        for value in values["weights"]:
            _integer(value, -32768, 32767, "weight")
    elif algorithm == TECH_AVAILABLE:
        _fields(values, {"tech_id", "faction_id", "expansion_enabled", "technologies"})
        _integer(values["tech_id"], 0, 88, "tech_id")
        _integer(values["faction_id"], 0, 7, "faction_id")
        if type(values["expansion_enabled"]) is not bool:
            raise ProtocolError("expansion_enabled must be boolean")
        _technology_rows(values["technologies"])
    elif algorithm == TECH_PREREQUISITE:
        _fields(values, {"ancestor_id", "tech_id", "max_depth", "technologies"})
        _integer(values["ancestor_id"], -2, 88, "ancestor_id")
        _integer(values["tech_id"], -2, 88, "tech_id")
        _integer(values["max_depth"], 0, 5, "max_depth")
        _technology_rows(values["technologies"])
    elif algorithm == BASIC_SWITCH_LOSS:
        _fields(values, {"base_id", "faction_id", "previous_item", "current_item", "minerals"})
        _integer(values["base_id"], 0, 7, "base_id")
        _integer(values["faction_id"], 1, 7, "faction_id")
        _integer(values["previous_item"], -64, 511, "previous_item")
        _integer(values["current_item"], -64, 511, "current_item")
        _integer(values["minerals"], 0, 1_000_000, "minerals")
    elif algorithm in (HUMAN_NUTRIENT_FACTOR, CUSTOM_NUTRIENT_FACTOR):
        required = {"faction_id", "nutrient_rule_factor", "growth"}
        _fields(values, required | ({"map_size_level"} if algorithm == HUMAN_NUTRIENT_FACTOR else set()))
        _integer(values["faction_id"], 1, 7, "faction_id")
        if algorithm in (HUMAN_NUTRIENT_FACTOR, HUMAN_MINERAL_FACTOR):
            _integer(values["map_size_level"], 0, 4, "map_size_level")
        _integer(values["nutrient_rule_factor"], 1, 100, "nutrient_rule_factor")
        _integer(values["growth"], -8, 10, "growth")
    elif algorithm in (HUMAN_MINERAL_FACTOR, CUSTOM_MINERAL_FACTOR):
        required = {"faction_id", "mineral_rule_factor", "industry"}
        _fields(values, required | ({"map_size_level"} if algorithm == HUMAN_MINERAL_FACTOR else set()))
        _integer(values["faction_id"], 1, 7, "faction_id")
        if algorithm in (HUMAN_NUTRIENT_FACTOR, HUMAN_MINERAL_FACTOR):
            _integer(values["map_size_level"], 0, 4, "map_size_level")
        _integer(values["mineral_rule_factor"], 1, 100, "mineral_rule_factor")
        _integer(values["industry"], -8, 10, "industry")

    elif algorithm == PROTOTYPE_BASE_COST:
        _fields(values, {"chassis_id", "weapon_id", "armor_id", "triad", "chassis_cost",
                         "missile", "offense", "weapon_mode", "weapon_cost", "armor_cost", "reactor"})
        for name, low, high in (("chassis_id", 0, 8), ("weapon_id", 0, 25), ("armor_id", 0, 13),
                                ("triad", 0, 2), ("offense", -1, 127), ("weapon_mode", 0, 14),
                                ("reactor", 1, 4)):
            _integer(values[name], low, high, name)
        for name in ("chassis_cost", "weapon_cost", "armor_cost"):
            _integer(values[name], 1, 32, name)
        if type(values["missile"]) is not bool:
            raise ProtocolError("missile must be boolean")
    elif algorithm == BASE_SQUARE_RESOURCES:
        _fields(values, {"faction_id", "base_id", "x", "y", "land", "river", "headquarters", "recycling_tanks"})
        _integer(values["faction_id"], 1, 7, "faction_id")
        _integer(values["base_id"], 0, 7, "base_id")
        if values["base_id"] not in (0, 1, 7):
            raise ProtocolError("base_id must be one of 0, 1, 7")
        _integer(values["x"], 0, 2, "x")
        _integer(values["y"], 0, 2, "y")
        if (values["x"], values["y"]) not in ((0, 0), (2, 2)):
            raise ProtocolError("base square must be (0,0) or (2,2)")
        for field in ("land", "river", "headquarters", "recycling_tanks"):
            if type(values[field]) is not bool:
                raise ProtocolError(field + " must be boolean")
        if not values["land"] and values["river"]:
            raise ProtocolError("sea fixture cannot have a river")


class ProbeError(Exception):
    """An invalid request, unsupported binary, or failed original execution."""


def load_image(path):
    """Verify the exact local executable before asking a PE parser to read it."""
    try:
        if path.stat().st_size != EXECUTABLE_SIZE:
            raise ProbeError(f"unsupported executable: expected {EXECUTABLE_SIZE} bytes")
        executable = path.read_bytes()
    except OSError as error:
        raise ProbeError(f"cannot read executable: {error}") from error
    fingerprint = hashlib.sha256(executable).hexdigest()
    if fingerprint != EXECUTABLE_SHA256:
        raise ProbeError(f"unsupported executable SHA-256: {fingerprint}")
    try:
        import pefile
    except ImportError as error:
        raise ProbeError("install the optional dependencies in requirements-reference.txt") from error
    try:
        pe = pefile.PE(data=executable, fast_load=True)
        if (pe.FILE_HEADER.Machine != 0x014C
                or pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE
                or pe.OPTIONAL_HEADER.SizeOfImage != IMAGE_SIZE):
            raise ProbeError("unexpected PE architecture or memory layout")
        image = pe.get_memory_mapped_image()
        pe.close()
    except pefile.PEFormatError as error:
        raise ProbeError(f"cannot parse original PE image: {error}") from error
    if len(image) > IMAGE_SIZE:
        raise ProbeError("original PE image exceeds its declared mapping")
    return image


class OriginalOracle:
    def __init__(self, image):
        try:
            import unicorn
            from unicorn import x86_const
        except ImportError as error:
            raise ProbeError("install the optional dependencies in requirements-reference.txt") from error
        self.unicorn = unicorn
        self.registers = x86_const
        self.image = image

    def metadata(self, algorithms=()):
        algorithms = tuple(algorithms)
        result = {
            "name": "smacx-original",
            "kind": "original-executable",
            "executable_sha256": EXECUTABLE_SHA256,
            "adapter_version": 1,
            "function": "x_dist",
            "address": "0x00579790",
            "engine": "unicorn",
            "engine_version": self.unicorn.__version__,
        }
        if any(algorithm != ALGORITHM for algorithm in algorithms if algorithm in FUNCTIONS):
            result.pop("function")
            result.pop("address")
            result["adapter_version"] = 2
            result["functions"] = [
                {"algorithm": algorithm, "function": FUNCTIONS[algorithm][0],
                 "address": f"0x{FUNCTIONS[algorithm][1]:08X}"}
                for algorithm in sorted(set(algorithms)) if algorithm in FUNCTIONS
            ]
        if BASE_SQUARE_RESOURCES in algorithms:
            result["adapter_version"] = 3
            result["functions"] = [item for item in result["functions"]
                                   if item["algorithm"] != BASE_SQUARE_RESOURCES] + [
                {"algorithm": BASE_SQUARE_RESOURCES, "resource": resource,
                 "function": function[0], "address": f"0x{function[1]:08X}"}
                for resource, function in BASE_RESOURCE_FUNCTIONS.items()
            ]
        if PROTOTYPE_BASE_COST in algorithms:
            result["adapter_version"] = 4
        if HUMAN_NUTRIENT_FACTOR in algorithms or CUSTOM_NUTRIENT_FACTOR in algorithms:
            result["adapter_version"] = 5
            result["readonly_original_tables"] = [
                {"name": "cost_factor nutrient switch", "address": "0x004E46C4", "size": 48}
            ]
        if BASIC_SWITCH_LOSS in algorithms:
            result["adapter_version"] = 6
            result["dependencies"] = [
                {"name": "cost_mode", "address": "0x004E4700", "end": "0x004E4802"},
                {"name": "facility bitfield", "address": "0x0050BA00", "end": "0x0050BA27"},
            ]
            result["fixture_rules"] = {"retool_strictness": 2, "retool_penalty_percent": 50,
                                       "retool_exemption_minerals": 10, "human": True,
                                       "installed_facilities": "none"}
        return result

    def distance(self, values):
        """Execute original x_dist; do not reproduce its decision branches here."""
        result = self.execute(ALGORITHM, (values["x1"], values["x2"]), self.map_fixture(values))
        width = values["width"]
        if result < 0 or result > width // 2 or result % 2:
            raise ProbeError("original execution returned an invalid same-row coordinate distance")
        return result // 2

    @staticmethod
    def map_fixture(values):
        return (
            (MAP_WIDTH, struct.pack("<I", values["width"])),
            (MAP_HALF_WIDTH, struct.pack("<I", values["width"] // 2)),
            (MAP_FLAGS, bytes([int(values.get("flat", False))])),
        )

    @staticmethod
    def technology_fixture(rows):
        # Sparse public fixtures define every omitted row as disabled/unowned.
        table = bytearray(89 * TECH_STRIDE)
        owners = bytearray(89)
        for index in range(89):
            struct.pack_into("<ii", table, index * TECH_STRIDE + 36, -2, -2)
        for row in rows:
            struct.pack_into("<ii", table, row["id"] * TECH_STRIDE + 36,
                             *row["prerequisites"])
            owners[row["id"]] = row["owners"]
        return ((TECH_TABLE, bytes(table)), (TECH_OWNERS, bytes(owners)))

    @staticmethod
    def base_square_fixture(values):
        # A 4x4 map has eight staggered tiles. Only the requested base square
        # is inhabited; all omitted records are synthetic zeroes.
        tiles = bytearray(44 * 8)
        offset = (values["y"] * 2 + values["x"] // 2) * 44
        tiles[offset] = 0x60 if values["land"] else 0x20
        tiles[offset + 2] = values["faction_id"]
        struct.pack_into("<I", tiles, offset + 8, 1 | (0x80 if values["river"] else 0))
        bases = bytearray(308 * 8)
        offset = values["base_id"] * 308
        struct.pack_into("<hh", bases, offset, values["x"], values["y"])
        bases[offset + 4] = values["faction_id"]
        bases[offset + 6] = 1
        bases[offset + 140] = (2 if values["headquarters"] else 0) | (8 if values["recycling_tanks"] else 0)
        return (
            (MAP_HALF_WIDTH, struct.pack("<i", 2)),
            (0x0094A30C, struct.pack("<I", 0x009F0000)),
            (0x009F0000, bytes(tiles)), (0x0097D040, bytes(bases)),
            (0x00949878, struct.pack("<i", 0)),  # no resource bonus
            (0x00945F60, struct.pack("<iii", 2, 1, 1)),  # base-square rules
            (0x00945F70, struct.pack("<iii", 2, 2, 2)),  # resource-bonus rules
            (0x00945F90, struct.pack("<iii", 1, 1, 1)),  # tank rules
            (0x0096CC2C + values["faction_id"] * FACTION_STRIDE, struct.pack("<i", 0)),
            (0x009A6614, struct.pack("<i", -1)),  # no governor faction
            (0x009A680C, struct.pack("<i", 0)),   # no dust cloud
            (0x0093A934, struct.pack("<i", 0)),   # no upkeep override
            (0x009A6818, struct.pack("<i", 0)),   # no solar flares
            (0x009A6520, struct.pack("<i", -1)),  # no Merchant Exchange
            (BASE_RESOURCE_CACHE, struct.pack("<i", 0)),
        )

    @staticmethod
    def prototype_fixture(values):
        # Only the selected component records are initialized. Names, techs,
        # abilities, world/faction state and non-read fields are outside scope.
        return (
            (0x0094A330 + values["chassis_id"] * 144 + 73,
             bytes((values["triad"], 0, 0, values["chassis_cost"], int(values["missile"])))),
            (0x0094AE60 + values["weapon_id"] * 16 + 8,
             bytes((values["offense"] & 255, 0, values["weapon_mode"], values["weapon_cost"]))),
            (0x0094F278 + values["armor_id"] * 16 + 10, bytes((values["armor_cost"],))),
        )

    def probe(self, algorithm, values):
        validate_input(algorithm, values)
        if algorithm == BASIC_SWITCH_LOSS:
            base = 0x0097D040 + 308 * values["base_id"]
            fixture = (
                (0x00949828, struct.pack("<iii", 2, 50, 10)),
                (HUMAN_FACTIONS, struct.pack("<I", 1 << values["faction_id"])),
                (base + 4, bytes((values["faction_id"],))),
                (base + 68, struct.pack("<i", values["previous_item"])),
                (base + 80, struct.pack("<i", values["current_item"])),
                (base + 156, struct.pack("<i", values["minerals"])),
                (base + 140, bytes(16)),  # no installed facilities / Skunkworks
            )
            return {"lost": self.execute(algorithm, (values["base_id"], values["current_item"]), fixture,
                                         dependencies=((0x004E4700, 0x004E4802), (0x0050BA00, 0x0050BA27)))}
        if algorithm in (HUMAN_NUTRIENT_FACTOR, CUSTOM_NUTRIENT_FACTOR):
            table_start, table_end = 0x004E46C4, 0x004E46F4
            fixture = (
                (HUMAN_FACTIONS, struct.pack("<I", 1 << values["faction_id"])),
                (MINERAL_RULE_FACTOR, struct.pack("<i", 10)),
                (0x00949754, struct.pack("<i", values["nutrient_rule_factor"])),
                (MAP_SIZE_LEVEL, struct.pack("<i", 99 if algorithm in (CUSTOM_NUTRIENT_FACTOR, CUSTOM_MINERAL_FACTOR) else values["map_size_level"])),
                (0x0096CC50 + values["faction_id"] * FACTION_STRIDE, struct.pack("<i", values["growth"])),
                # Preserve the pinned executable's own switch table verbatim.
                # These bytes are read only from the local verified image;
                # no original data or computed answers live in this adapter.
                (table_start, self.image[table_start - IMAGE_BASE:table_end - IMAGE_BASE]),
            )
            return {"factor": self.execute(algorithm, (values["faction_id"], 1, -1), fixture)}
        if algorithm == PROTOTYPE_BASE_COST:
            arguments = tuple(values[name] for name in ("chassis_id", "weapon_id", "armor_id")) + (0, values["reactor"])
            return {"rows": self.execute(algorithm, arguments, self.prototype_fixture(values),
                                         allow_argument_writes=True)}
        if algorithm == BASE_SQUARE_RESOURCES:
            arguments = tuple(values[name] for name in ("faction_id", "base_id", "x", "y")) + (0,)
            return {resource: self.execute(
                algorithm, arguments, self.base_square_fixture(values), function=function,
                dependencies=BASE_RESOURCE_DEPENDENCIES,
                mutable=((BASE_RESOURCE_CACHE, BASE_RESOURCE_CACHE + 4),),
                allow_argument_writes=True,
            ) for resource, function in BASE_RESOURCE_FUNCTIONS.items()}
        if algorithm == ALGORITHM:
            return {"distance": self.distance(values)}
        if algorithm == VECTOR_DISTANCE:
            arguments = tuple(values[name] for name in ("x1", "y1", "x2", "y2"))
            result = self.execute(algorithm, arguments, self.map_fixture(values))
            return {"distance": result}
        if algorithm == RAW_VECTOR_DISTANCE:
            return {"distance": self.execute(algorithm, (values["dx"], values["dy"]))}
        if algorithm == TECH_CATEGORY:
            fixture = ((TECH_TABLE + 20, struct.pack("<iiii", *values["weights"])),)
            return {"category": self.execute(algorithm, (0,), fixture)}
        if algorithm == HAS_TECH:
            rows = []
            if 0 <= values["tech_id"] <= 88:
                rows.append({"id": values["tech_id"], "prerequisites": values["prerequisites"],
                             "owners": values["owners"]})
            result = self.execute(algorithm, (values["tech_id"], values["faction_id"]),
                                  self.technology_fixture(rows))
            if result not in (0, 1):
                raise ProbeError("original technology predicate returned a non-boolean value")
            return {"has_tech": bool(result)}
        if algorithm in (HUMAN_MINERAL_FACTOR, CUSTOM_MINERAL_FACTOR):
            # Human status bypasses AI/difficulty dependencies. Mineral mode
            # and base=-1 exclude nutrient and per-base effects. Every data
            # read on this bounded path has an explicit synthetic fixture.
            fixture = (
                (HUMAN_FACTIONS, struct.pack("<I", 1 << values["faction_id"])),
                (MINERAL_RULE_FACTOR, struct.pack("<i", values["mineral_rule_factor"])),
                (MAP_SIZE_LEVEL, struct.pack("<i", 99 if algorithm in (CUSTOM_NUTRIENT_FACTOR, CUSTOM_MINERAL_FACTOR) else values["map_size_level"])),
                (FACTION_INDUSTRY + values["faction_id"] * FACTION_STRIDE,
                 struct.pack("<i", values["industry"])),
            )
            return {"factor": self.execute(algorithm, (values["faction_id"], 0, -1), fixture)}
        fixture = self.technology_fixture(values["technologies"])
        if algorithm == TECH_AVAILABLE:
            fixture += ((EXPANSION_ENABLED, struct.pack("<I", values["expansion_enabled"])),)
            arguments = (values["tech_id"], values["faction_id"])
            key = "available"
        elif algorithm == TECH_PREREQUISITE:
            arguments = (values["ancestor_id"], values["tech_id"], values["max_depth"])
            key = "is_prerequisite"
        else:
            raise ProbeError(f"unsupported algorithm: {algorithm}")
        result = self.execute(algorithm, arguments, fixture)
        if result not in (0, 1):
            raise ProbeError("original technology predicate returned a non-boolean value")
        return {key: bool(result)}

    def execute(self, algorithm, arguments, fixture=(), *, function=None,
                dependencies=(), mutable=(), allow_argument_writes=False, readback=(),
                instruction_limit=None, timeout_microseconds=TIMEOUT_MICROSECONDS):
        """Execute original instructions and optionally return declared fixture bytes.

        With readback ranges, return (result, bytes for each range in order).
        Without them, return the signed integer result.
        """
        uc = self.unicorn
        regs = self.registers
        _name, entry, end = function or FUNCTIONS[algorithm]
        allowed_code = ((entry, end),) + tuple(dependencies)
        fixture_ranges = tuple((start, start + len(data)) for start, data in fixture)
        if any(not any(low <= start < end <= high for low, high in fixture_ranges)
               for start, end in mutable):
            raise ProbeError("mutable range must be fully initialized by its fixture")

        if any(not any(low <= start < end <= high for low, high in fixture_ranges)
               for start, end in readback):
            raise ProbeError("readback range must be fully initialized by its fixture")
        if algorithm in (ALGORITHM, VECTOR_DISTANCE, RAW_VECTOR_DISTANCE):
            allowed_code += ((ABS, 0x00644F45),)
        if instruction_limit is None:
            instruction_limit = MAX_INSTRUCTIONS * (10 if algorithm == TECH_PREREQUISITE else 1)
        if type(instruction_limit) is not int or not 1 <= instruction_limit <= 100_000:
            raise ProbeError("invalid original execution instruction limit")
        if type(timeout_microseconds) is not int or not 1 <= timeout_microseconds <= 2_000_000:
            raise ProbeError("invalid original execution timeout")
        emulator = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_32)
        # Copy only verified function/fixture pages, always into a new emulator.
        # This preserves fresh state while avoiding a full PE mapping per case.
        image_ranges = allowed_code + tuple((start, start + len(data)) for start, data in fixture)
        pages = {page for start, end in image_ranges
                 for page in range(start & ~(PAGE_SIZE - 1), end, PAGE_SIZE)}
        for page in pages:
            if not IMAGE_BASE <= page < IMAGE_BASE + IMAGE_SIZE:
                raise ProbeError("fixture page is outside the verified image")
            emulator.mem_map(page, PAGE_SIZE, uc.UC_PROT_READ)
            offset = page - IMAGE_BASE
            emulator.mem_write(page, self.image[offset:offset + PAGE_SIZE].ljust(PAGE_SIZE, b"\x00"))
        for address, data in fixture:
            emulator.mem_write(address, data)
        for start, end in allowed_code:
            for page in range(start & ~(PAGE_SIZE - 1), end, PAGE_SIZE):
                emulator.mem_protect(page, PAGE_SIZE, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        for start, end in mutable:
            for page in range(start & ~(PAGE_SIZE - 1), end, PAGE_SIZE):
                if any(low < page + PAGE_SIZE and high > page for low, high in allowed_code):
                    raise ProbeError("mutable fixture cannot share a code page")
                emulator.mem_protect(page, PAGE_SIZE, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
        emulator.mem_map(STACK_BASE, STACK_SIZE, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
        emulator.mem_map(RETURN_ADDRESS, PAGE_SIZE, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        stack_pointer = STACK_BASE + STACK_SIZE - 0x100
        arguments = struct.pack("<" + "I" * (len(arguments) + 1), RETURN_ADDRESS,
                                *(value & 0xFFFFFFFF for value in arguments))
        emulator.mem_write(stack_pointer, arguments)
        emulator.reg_write(regs.UC_X86_REG_ESP, stack_pointer)
        emulator.reg_write(regs.UC_X86_REG_EFLAGS, 0x202)
        preserved = {
            regs.UC_X86_REG_EBX: 0x11223344,
            regs.UC_X86_REG_ESI: 0x55667788,
            regs.UC_X86_REG_EDI: 0x99AABBCC,
            regs.UC_X86_REG_EBP: 0x13572468,
        }
        for register, value in preserved.items():
            emulator.reg_write(register, value)
        failure = []
        instructions = 0

        def stop(message):
            failure.append(message)
            emulator.emu_stop()

        def check_code(_emulator, address, size, _data):
            nonlocal instructions
            instructions += 1
            if not any(start <= address and address + size <= end
                       for start, end in allowed_code):
                stop(f"original execution left the permitted functions at 0x{address:08X}")

        def check_read(_emulator, _access, address, size, _value, _data):
            ranges = ((STACK_BASE, STACK_BASE + STACK_SIZE),) + tuple(
                (start, start + len(data)) for start, data in fixture
            )
            if not any(start <= address and address + size <= end for start, end in ranges):
                stop(f"original execution read outside its fixture at 0x{address:08X}")

        def check_write(_emulator, _access, address, size, _value, _data):
            ranges = ((STACK_BASE, STACK_BASE + STACK_SIZE),) + tuple(mutable)
            if not any(start <= address and address + size <= end for start, end in ranges):
                stop(f"original execution wrote outside its writable fixture at 0x{address:08X}")

        def invalid_memory(_emulator, _access, address, _size, _value, _data):
            failure.append(f"original execution accessed unavailable memory at 0x{address:08X}")
            return False

        def interrupt(_emulator, number, _data):
            stop(f"original execution attempted interrupt {number}")

        emulator.hook_add(uc.UC_HOOK_CODE, check_code)
        emulator.hook_add(uc.UC_HOOK_MEM_READ, check_read)
        if mutable:
            emulator.hook_add(uc.UC_HOOK_MEM_WRITE, check_write)
        emulator.hook_add(uc.UC_HOOK_MEM_INVALID, invalid_memory)
        emulator.hook_add(uc.UC_HOOK_INTR, interrupt)
        try:
            emulator.emu_start(entry, RETURN_ADDRESS, timeout=timeout_microseconds,
                               count=instruction_limit)
        except uc.UcError as error:
            raise ProbeError(failure[0] if failure else f"original execution failed: {error}") from error
        if failure:
            raise ProbeError(failure[0])
        if emulator.reg_read(regs.UC_X86_REG_EIP) != RETURN_ADDRESS:
            raise ProbeError("original execution did not return before its instruction/time limit")
        if not 0 < instructions < instruction_limit:
            raise ProbeError("original execution exceeded its instruction limit")
        if emulator.reg_read(regs.UC_X86_REG_ESP) != stack_pointer + 4:
            raise ProbeError("original execution returned with an invalid cdecl stack")
        checked_arguments = arguments[:4] if allow_argument_writes else arguments
        if bytes(emulator.mem_read(stack_pointer, len(checked_arguments))) != checked_arguments:
            raise ProbeError("original execution changed its return address or arguments")
        if any(emulator.reg_read(register) != value for register, value in preserved.items()):
            raise ProbeError("original execution changed a callee-preserved register")
        result = struct.unpack("<i", struct.pack("<I", emulator.reg_read(regs.UC_X86_REG_EAX)))[0]
        if readback:
            return result, tuple(bytes(emulator.mem_read(start, end - start))
                                 for start, end in readback)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path,
                        help="local unmodified GOG Alien Crossfire v2.0 terranx.exe")
    arguments = parser.parse_args()
    try:
        cases = load_request()["cases"]
        # Validate the complete batch before executing any original instructions.
        for case in cases:
            validate_input(case["algorithm"], case["input"])
        oracle = OriginalOracle(load_image(arguments.exe))
        results = []
        for case in cases:
            if case["algorithm"] not in FUNCTIONS:
                results.append({"id": case["id"], "status": "unsupported",
                                "reason": f"unsupported algorithm: {case['algorithm']}"})
            else:
                results.append({"id": case["id"], "status": "ok",
                                "output": oracle.probe(case["algorithm"], case["input"])})
        write_response(oracle.metadata(case["algorithm"] for case in cases), results)
    except (ProbeError, ProtocolError, OSError, UnicodeError) as error:
        print(f"original adapter: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
