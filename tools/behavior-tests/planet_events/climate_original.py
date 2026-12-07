"""Measure climate scheduling, shoreline changes and native husk awards in GOG SMAX."""

from pathlib import Path
import struct

from economy import blocks
from economy.reference_runner import run_contract
from original import FACTION_STRIDE, IMAGE_BASE, STACK_BASE, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "planet_events.climate.v1"
SCHEDULE = ("turn upkeep: pending sea-level step", 0x525AF9, 0x525B6E)
BLOOM = ("base_ecology: damage and bloom-site search gate", 0x4F67F0, 0x4F68AF)
WARMING = ("base_ecology: post-bloom warming", 0x4F752A, 0x4F762B)
SPAWN = ("base_ecology: residual native spawn request", 0x4F743F, 0x4F7501)
RESERVE = ("veh_init: vehicle pool reservation", 0x5C03D0, 0x5C0408)
COUNCIL = ("council_action: action dispatch", 0x52BF60, 0x52BF97)
SHADE = ("council_action: solar shade schedule", 0x52BFD1, 0x52C013)
MELT = ("council_action: melt schedule", 0x52C0A6, 0x52C0E8)
SHORE = ("world_shorelines: one tile", 0x5C3F94, 0x5C3FE2)
ALT_SET = ("alt_set", 0x591290, 0x591894)
LANDMARK = ("delete_landmark", 0x5927D0, 0x592938)
BASE_AT = ("base_at", 0x4E3A50, 0x4E3B7F)
VEH_AT = ("veh_at", 0x5BFE90, 0x5BFF9E)
STACK_FIX = ("stack_fix: empty stack", 0x5B8E10, 0x5B8E25)
HUSKS = ("battle_kill: planetpearl tally", 0x5060CB, 0x506109)
MORALE = ("morale_veh: wild unit", 0x5C0E40, 0x5C0E7C)
LIFE = ("morale_alien", 0x501350, 0x5014F1)
CREDIT = ("battle_fight_2: energy credit", 0x50B203, 0x50B231)
FUNCTIONS = (SCHEDULE, BLOOM, WARMING, SPAWN, RESERVE, COUNCIL, SHADE, MELT, SHORE, ALT_SET, LANDMARK,
             BASE_AT, VEH_AT, STACK_FIX, HUSKS, MORALE, LIFE, CREDIT)
SCHEDULE_BASE, SEA_LEVEL, COUNCIL_LEVEL, WARMING_LEVEL = 0x9A67CC, 0x94987C, 0x949880, 0x9A6824
STEP, THRESHOLD, PROGRESS, PENDING = range(SCHEDULE_BASE, SCHEDULE_BASE + 16, 4)
SCHEDULE_FIELDS = dict(step=STEP, threshold=THRESHOLD, progress=PROGRESS, pending=PENDING)
MAP, BASE, VEHICLES = 0x880000, 0x97D040, 0x952828
SP, BP = STACK_BASE + 0x400, STACK_BASE + 0x800
STATE_RANGE = {"step": (0, 1000), "threshold": (1, 1000), "progress": (0, 2000),
               "pending": (-1000, 1000)}
LIMITS = {
    "schedule": STATE_RANGE | {"sea_level": (-200, 200)},
    "council": STATE_RANGE | {"council_level": (-1000, 1000), "action": (5, 7),
                              "magnitude": (1, 100), "turn": (1, 2000),
                              "prior_count": (0, 1000), "previous_turn": (0, 2000)},
    "warming": STATE_RANGE | {"sea_level": (-200, 200), "council_level": (-1000, 1000),
                               "warming_level": (0, 1000), "numerator": (0, 100),
                               "denominator": (1, 100), "magnitude": (1, 100),
                               "clean_mineral_modifier": (0, 200), "difficulty": (0, 5),
                               "slot": (1, 7), "human_mask": (0, 255)},
    "bloom_gate": {"slot": (1, 7), "pending_planet": (-6, 6), "eco_damage": (0, 255),
                   "accumulator": (0, 10000), "random_draw": (0, 32767),
                   "game_state": (0, 0x100009), "scenario_rules": (0, 0x200000)},
    "spawn": {"x": (0, 7), "y": (0, 7), "slot": (1, 7), "region": (1, 126),
              "region_bases": (0, 100), "occupant_flags": (0, 3), "occupant_slot": (0, 7),
              "clean_mineral_modifier": (0, 100), "prior_spawns": (0, 9), "population": (1, 64),
              "random_draw": (0, 32767), "expansion": (0, 1), "vehicle_count": (0, 2048)},
    "shoreline": {"old_band": (2, 3), "climate_low_bits": (0, 31), "contour": (0, 255),
                  "sea_level": (-200, 200), "items": (0, 0xFFFFFFFF)},
    "pearls": {"recipient": (1, 7), "defeated_owner": (0, 7), "killer_owner": (0, 7),
               "turn": (0, 1000), "prototype": (8, 15), "life_flags": (0, 3),
               "life_state_bit": (0, 1), "planet": (-6, 6), "prior_tally": (0, 1000),
               "credits": (0, 100000), "apply_credit": (0, 1)},
}


def validate_input(data):
    op = data.get("operation") if isinstance(data, dict) else None
    if not isinstance(op, str) or op not in LIMITS:
        raise ProtocolError("unknown planetary climate operation")
    _fields(data, {"operation", *LIMITS[op]})
    for key, (low, high) in LIMITS[op].items():
        _integer(data[key], low, high, key)
    if op == "bloom_gate" and (data["game_state"] & ~0x100009 or data["scenario_rules"] & ~0x200000):
        raise ProtocolError("only the declared game-state and scenario bits are supported")
    if op == "spawn" and ((data["x"] + data["y"]) % 2 or data["region"] in (63, 64)):
        raise ProtocolError("spawn needs a staggered tile in a land or sea region")
    if op == "shoreline" and data["items"] & 3:
        raise ProtocolError("shoreline fixture must be free of bases and units")
    if op == "pearls" and data["prototype"] not in (8, 9, 10, 14, 15):
        raise ProtocolError("unsupported native prototype")


def pe_data(oracle, address, size):
    offset = address - IMAGE_BASE
    return address, oracle.image[offset:offset + size]


def machine(oracle, functions, words, *, records=(), writable=(), stack_fields=None, stops=()):
    stack = bytearray(0x1000)
    for address, value in (stack_fields or {}).items():
        struct.pack_into("<i", stack, address - STACK_BASE, value)
    fixture = [(STACK_BASE, stack), *records]
    fixture.extend((address, struct.pack("<i", value)) for address, value in words.items())
    code = [f[1:] for f in functions] + [(stop, stop + 15) for stop in stops]
    return blocks.Blocks(oracle.image, code, fixture,
                         [(STACK_BASE, STACK_BASE + len(stack)), *writable])


def word_ranges(addresses):
    return [(addr, addr + 4) for addr in addresses]


def run_until(cpu, start, stops, registers):
    """Stop before either original continuation without skipping a taken branch."""
    for name, value in registers.items():
        cpu.cpu.reg_write(getattr(cpu.registers, "UC_X86_REG_" + name), value)
    hooks = [cpu.cpu.hook_add(cpu.uc.UC_HOOK_CODE, lambda emu, *_: emu.emu_stop(),
                                 begin=address, end=address) for address in stops[1:]]
    try:
        cpu.cpu.emu_start(start, stops[0], timeout=1_000_000, count=1000)
    except cpu.uc.UcError as error:
        raise ProbeError(f"climate checkpoint failed at {cpu.reg('eip'):#x}: {error}") from error
    finally:
        for hook in hooks:
            cpu.cpu.hook_del(hook)
    if cpu.failure or cpu.reg("eip") not in stops:
        raise ProbeError(cpu.failure or "climate checkpoint did not reach a declared stop")
    return cpu.reg("eip")


def schedule_words(data):
    return {address: data[field] for field, address in SCHEDULE_FIELDS.items()}


def schedule_state(cpu):
    return {field: cpu.i32(address) for field, address in SCHEDULE_FIELDS.items()}


def schedule(oracle, data):
    words = schedule_words(data) | {SEA_LEVEL: data["sea_level"]}
    # The bypass target lies after the intervening climate and UI calls.
    bypass = 0x525BAF
    cpu = machine(oracle, (SCHEDULE,), words, writable=word_ranges((PROGRESS, PENDING, SEA_LEVEL)),
                  stops=(bypass, SCHEDULE[2]))
    stop = run_until(cpu, SCHEDULE[1], (bypass, SCHEDULE[2]), {"EBX": 0})
    return schedule_state(cpu) | {"sea_level": cpu.i32(SEA_LEVEL), "refresh_requested": stop == SCHEDULE[2]}


def council(oracle, data):
    action = data["action"]
    count = 0x9A6618 + 4 * action
    turn = 0x9A6644 + 4 * action
    words = schedule_words(data) | {
        COUNCIL_LEVEL: data["council_level"], 0x9502E0: data["magnitude"],
        0x9A64D4: data["turn"], count: data["prior_count"], turn: data["previous_turn"],
    }
    # Both original branches stop at the first notice-formatting call.
    funcs = (COUNCIL, SHADE, MELT)
    cpu = machine(oracle, funcs, words, records=[pe_data(oracle, 0x52C650, 28)],
                  writable=word_ranges([*SCHEDULE_FIELDS.values(), COUNCIL_LEVEL, count, turn]),
                  stack_fields={SP + 4: action}, stops=(SHADE[2], MELT[2]))
    stop = run_until(cpu, COUNCIL[1], (SHADE[2], MELT[2]), {"ESP": SP})
    return schedule_state(cpu) | {
        "council_level": cpu.i32(COUNCIL_LEVEL), "action_count": cpu.i32(count),
        "last_action_turn": cpu.i32(turn), "branch": "melt" if stop == MELT[2] else "shade",
    }


def warming(oracle, data):
    slot = data["slot"]
    words = schedule_words(data) | {
        SEA_LEVEL: data["sea_level"], COUNCIL_LEVEL: data["council_level"],
        WARMING_LEVEL: data["warming_level"], 0x9502E0: data["magnitude"],
        0x94984C: data["numerator"], 0x949850: data["denominator"], 0x9A64C4: data["difficulty"],
        0x9A64E8: data["human_mask"], 0x96CE44 + slot * FACTION_STRIDE: data["clean_mineral_modifier"],
    }
    cpu = machine(oracle, (WARMING,), words, stack_fields={BP - 8: slot * FACTION_STRIDE, BP - 0x3C: 1 << slot},
                  writable=word_ranges([*SCHEDULE_FIELDS.values(), COUNCIL_LEVEL, WARMING_LEVEL]),
                  stops=(0x4F76EE, WARMING[2]))
    stop = run_until(cpu, WARMING[1], (0x4F76EE, WARMING[2]), {"ESP": SP, "EBP": BP})
    return schedule_state(cpu) | {
        "warming_level": cpu.i32(WARMING_LEVEL), "council_level": cpu.i32(COUNCIL_LEVEL),
        "schedule_issued": stop == WARMING[2],
    }


def bloom_gate(oracle, data):
    slot = data["slot"]
    counter = 0x96D1DC + slot * FACTION_STRIDE
    words = {0x90EA30: BASE, 0x96CC48 + slot * FACTION_STRIDE: data["pending_planet"],
             BASE + 72: data["eco_damage"], counter: data["accumulator"],
             0x9A64C0: data["game_state"], 0x9A649C: data["scenario_rules"]}
    cpu = machine(oracle, (BLOOM,), words, records=[(BASE + 4, bytes([slot]))],
                  writable=word_ranges([counter]), stops=(0x4F79AC, BLOOM[2]))
    cpu.run(BLOOM[1], 0x4F6859, {"esp": SP})
    # Resume at the original call's return edge with the explicitly supplied
    # CRT random draw. No synthetic implementation calculates a random value.
    funcs_stop = 0x4F688B
    cpu.run(0x4F685E, funcs_stop, {"eax": data["random_draw"]})
    draw, threshold = cpu.reg("ecx"), cpu.reg("eax")
    # The search-block entry is also the normal end of BLOOM.
    stop = run_until(cpu, funcs_stop, (0x4F79AC, BLOOM[2]), {})
    return {"accumulator": cpu.i32(counter), "roll": draw, "threshold": threshold,
            "search_requested": stop == BLOOM[2]}


def spawn(oracle, data):
    x, y = data["x"], data["y"]
    faction = FACTION_STRIDE * data["slot"]
    address = MAP + 44 * (4 * y + x // 2)
    tile = bytearray(44)
    tile[2], tile[3], tile[8] = data["occupant_slot"], data["region"], data["occupant_flags"]
    count = 0x9A64C8
    words = {0x68FAF0: 4, 0x94A30C: MAP, 0x90EA30: BASE, 0x96CE44 + faction: data["clean_mineral_modifier"],
             0x9A6488: data["expansion"], count: data["vehicle_count"]}
    records = [(address, tile), (BASE + 6, bytes([data["population"]])),
               (0x96DB5C + faction + data["region"], bytes([data["region_bases"]]))]
    stack = {BP - 0x20: x // 2, BP - 0x1C: x, BP - 0x10: y, BP - 8: faction,
             BP - 0x24: data["prior_spawns"]}
    bypass, draw_call, request = 0x4F752A, 0x4F74D5, 0x4F74FC
    cpu = machine(oracle, (SPAWN, RESERVE), words, records=records, stack_fields=stack,
                  writable=word_ranges([count]), stops=(bypass, RESERVE[2], SPAWN[2]))
    stop = run_until(cpu, SPAWN[1], (bypass, draw_call, request),
                     {"EBP": BP, "ESP": SP, "ESI": y, "EDI": faction})
    used_draw = stop == draw_call
    if used_draw:
        cpu.run(0x4F74DA, request, {"eax": data["random_draw"]})
        stop = request
    result = {"requested": None, "random_draw_used": used_draw, "pool_result": None,
              "vehicle_count": cpu.i32(count)}
    if stop == request:
        args = struct.unpack("<4i", cpu.read(cpu.reg("esp"), 16))
        result["requested"] = dict(zip(("prototype", "owner", "x", "y"), args))
        # Continue through the original call and its capacity check and slot-count update.
        cpu.run(request, RESERVE[1])
        stop = run_until(cpu, RESERVE[1], (SPAWN[2], RESERVE[2]), {})
        if stop == SPAWN[2] and cpu.reg("eax") != 0xFFFFFFFF:
            raise ProbeError("unexpected vehicle-pool return")
        result["pool_result"] = "reserved" if stop == RESERVE[2] else "full"
        result["vehicle_count"] = cpu.i32(count)
    return result


def shoreline(oracle, data):
    x, y = 3, 3
    address = MAP + 44 * (4 * y + x // 2)
    tile = bytearray(44)
    tile[0] = data["old_band"] << 5 | data["climate_low_bits"]
    tile[1], tile[5], tile[7] = data["contour"], 0x80, 255
    struct.pack_into("<I", tile, 8, data["items"])
    for slot in range(1, 8):
        struct.pack_into("<I", tile, 12 + 4 * slot, 1 << (slot + 1))
    words = {0x949870: 8, 0x949874: 8, 0x68FAF0: 4, 0x94A30C: MAP, SEA_LEVEL: data["sea_level"],
             0x9A64D4: 2, 0x9B22EC: 0, 0x90D91C: 0}
    funcs = (SHORE, ALT_SET, LANDMARK, BASE_AT, VEH_AT, STACK_FIX)
    cpu = machine(oracle, funcs, words, records=[(address, tile), pe_data(oracle, 0x68FB4C, 28)],
                  writable=[(address, address + 44), (0x90D91C, 0x90D920)])
    cpu.run(SHORE[1], SHORE[2], {"esp": SP, "ebx": y, "esi": x})
    final = cpu.read(address, 44)
    return {"band": final[0] >> 5, "climate_low_bits": final[0] & 31, "contour": final[1],
            "rocky_flags": final[5], "items": struct.unpack_from("<I", final, 8)[0],
            "visible_items": list(struct.unpack_from("<7I", final, 16)), "draw_state": cpu.i32(0x90D91C)}


def pearls(oracle, data):
    caller = BP + 0x200
    recipient = data["recipient"]
    balance = 0x96CC00 + FACTION_STRIDE * recipient
    vehicles = bytearray(52 * 2)
    struct.pack_into("<IHH", vehicles, 4, data["life_state_bit"] << 8, data["life_flags"] << 3,
                     data["prototype"])
    vehicles[14], vehicles[66] = data["defeated_owner"], data["killer_owner"]
    words = {0x9A64D4: data["turn"], balance: data["credits"],
             0x96CC48 + FACTION_STRIDE * recipient: data["planet"],
             0x96CC74 + FACTION_STRIDE * recipient: data["planet"]}
    tally = caller - 0x58
    stack = {BP + 8: 0, BP + 0x14: tally, tally: data["prior_tally"],
             caller + 0xC: data["apply_credit"], caller - 0x7C: FACTION_STRIDE * recipient}
    funcs = (HUSKS, MORALE, LIFE, CREDIT)
    cpu = machine(oracle, funcs, words, records=[(VEHICLES, vehicles)], stack_fields=stack,
                  writable=word_ranges([balance]), stops=(CREDIT[2], 0x50B2FA))
    grades = []
    cpu.cpu.hook_add(cpu.uc.UC_HOOK_CODE, lambda *_: grades.append(cpu.reg("eax")),
                     begin=0x5060FA, end=0x5060FA)
    cpu.run(HUSKS[1], HUSKS[2], {"esp": SP, "ebp": BP, "edi": 0, "eax": 1})
    # The first stop is immediately before the refresh call; the other is the
    # caller's bypass after the refresh and map redraw block.
    run_until(cpu, CREDIT[1], (CREDIT[2], 0x50B2FA), {"ESP": SP, "EBP": caller})
    return {"lifecycle": grades[0] if grades else None, "tally": cpu.i32(tally), "credits": cpu.i32(balance)}


def observe(oracle, data):
    return {"schedule": schedule, "council": council, "warming": warming,
            "bloom_gate": bloom_gate, "spawn": spawn, "shoreline": shoreline, "pearls": pearls}[data["operation"]](oracle, data)


if __name__ == "__main__":
    raise SystemExit(run_contract(__file__, ALGORITHM, validate_input, observe, FUNCTIONS, [Path(blocks.__file__)]))
