"""Measure climate scheduling, shoreline changes and native husk awards in Classic SMAC."""

import struct

from classic_smac.core import FACTION_STRIDE
from original import STACK_BASE, ProbeError
from planet_events.climate_original import machine, pe_data, run_until, word_ranges


ALGORITHM = "planet_events.climate.v1"
SCHEDULE_INIT = ("turn upkeep: scheduling register initialization", 0x53A53B, 0x53A540)
SCHEDULE = ("turn upkeep: pending sea-level step", 0x53A769, 0x53A7D8)
BLOOM = ("base_ecology: damage and bloom-site search gate", 0x50B640, 0x50B6F6)
WARMING = ("base_ecology: post-bloom warming", 0x50C2A1, 0x50C3A4)
SPAWN = ("base_ecology: residual native spawn request", 0x50C1DF, 0x50C285)
RESERVE = ("veh_init: vehicle pool reservation", 0x5D8520, 0x5D8556)
COUNCIL = ("council_action: action dispatch", 0x540BB0, 0x540BE6)
SHADE = ("council_action: solar shade schedule", 0x540C17, 0x540C56)
MELT = ("council_action: melt schedule", 0x540CA8, 0x540CE7)
SHORE = ("world_shorelines: one tile", 0x5DBE87, 0x5DBED5)
ALT_SET = ("alt_set", 0x5A8690, 0x5A8CE2)
LANDMARK = ("delete_landmark", 0x5A9DC0, 0x5A9F29)
BASE_AT = ("base_at", 0x4F9320, 0x4F944C)
VEH_AT = ("veh_at", 0x5D7FE0, 0x5D80EA)
STACK_FIX = ("stack_fix: empty stack", 0x5D04D0, 0x5D04DF)
HUSKS = ("battle_kill: planetpearl tally", 0x51A101, 0x51A13D)
MORALE = ("morale_veh: wild unit", 0x5D8F50, 0x5D8F86)
LIFE = ("morale_alien", 0x515D50, 0x515E0A)
CREDIT = ("battle_fight_2: energy credit", 0x51F3C0, 0x51F3F4)
FUNCTIONS = (SCHEDULE_INIT, SCHEDULE, BLOOM, WARMING, SPAWN, RESERVE, COUNCIL, SHADE, MELT, SHORE, ALT_SET, LANDMARK,
             BASE_AT, VEH_AT, STACK_FIX, HUSKS, MORALE, LIFE, CREDIT)
SCHEDULE_BASE, SEA_LEVEL, COUNCIL_LEVEL, WARMING_LEVEL = 0x95A258, 0x9B8B04, 0x9B8B08, 0x95A2B0
STEP, THRESHOLD, PROGRESS, PENDING = range(SCHEDULE_BASE, SCHEDULE_BASE + 16, 4)
SCHEDULE_FIELDS = dict(step=STEP, threshold=THRESHOLD, progress=PROGRESS, pending=PENDING)
MAP, BASE, VEHICLES = 0x880000, 0x96F1B0, 0x9951B0
SP, CALLER_SP = STACK_BASE + 0x400, STACK_BASE + 0x800


def schedule_words(data):
    return {address: data[field] for field, address in SCHEDULE_FIELDS.items()}


def schedule_state(cpu):
    return {field: cpu.i32(address) for field, address in SCHEDULE_FIELDS.items()}


def schedule(oracle, data):
    words = schedule_words(data) | {SEA_LEVEL: data["sea_level"]}
    # The bypass target lies after the intervening climate and UI calls.
    bypass = 0x53A81B
    cpu = machine(oracle, (SCHEDULE_INIT, SCHEDULE), words, writable=word_ranges((PROGRESS, PENDING, SEA_LEVEL)),
                  stops=(bypass, SCHEDULE[2]))
    cpu.run(*SCHEDULE_INIT[1:])
    stop = run_until(cpu, SCHEDULE[1], (bypass, SCHEDULE[2]), {})
    return schedule_state(cpu) | {"sea_level": cpu.i32(SEA_LEVEL), "refresh_requested": stop == SCHEDULE[2]}


def council(oracle, data):
    action = data["action"]
    count = 0x95A0A4 + 4 * action
    turn = 0x95A0D0 + 4 * action
    words = schedule_words(data) | {
        COUNCIL_LEVEL: data["council_level"], 0x9BA3D8: data["magnitude"],
        0x959FDC: data["turn"], count: data["prior_count"], turn: data["previous_turn"],
    }
    # Both original branches stop at the first notice-formatting call.
    funcs = (COUNCIL, SHADE, MELT)
    cpu = machine(oracle, funcs, words, records=[pe_data(oracle, 0x54120C, 28)],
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
        WARMING_LEVEL: data["warming_level"], 0x9BA3D8: data["magnitude"],
        0x9BA53C: data["numerator"], 0x9BA540: data["denominator"], 0x959FCC: data["difficulty"],
        0x959FF0: data["human_mask"], 0x95D608 + slot * FACTION_STRIDE: data["clean_mineral_modifier"],
    }
    cpu = machine(oracle, (WARMING,), words, stack_fields={SP + 0x14: slot * FACTION_STRIDE, SP + 0x44: 1 << slot},
                  writable=word_ranges([*SCHEDULE_FIELDS.values(), COUNCIL_LEVEL, WARMING_LEVEL]),
                  stops=(0x50C46A, WARMING[2]))
    stop = run_until(cpu, WARMING[1], (0x50C46A, WARMING[2]), {"ESP": SP})
    return schedule_state(cpu) | {
        "warming_level": cpu.i32(WARMING_LEVEL), "council_level": cpu.i32(COUNCIL_LEVEL),
        "schedule_issued": stop == WARMING[2],
    }


def bloom_gate(oracle, data):
    slot = data["slot"]
    counter = 0x95D9A0 + slot * FACTION_STRIDE
    words = {0x918720: BASE, 0x95D410 + slot * FACTION_STRIDE: data["pending_planet"],
             BASE + 72: data["eco_damage"], counter: data["accumulator"],
             0x959FC8: data["game_state"], 0x959FA4: data["scenario_rules"]}
    cpu = machine(oracle, (BLOOM,), words, records=[(BASE + 4, bytes([slot]))],
                  writable=word_ranges([counter]), stops=(0x50C70B, BLOOM[2]))
    cpu.run(BLOOM[1], 0x50B6A0, {"esp": SP})
    # Resume at the original call's return edge with the explicitly supplied
    # CRT random draw. No synthetic implementation calculates a random value.
    funcs_stop = 0x50B6D0
    cpu.run(0x50B6A5, funcs_stop, {"eax": data["random_draw"]})
    draw, threshold = cpu.reg("ecx"), cpu.reg("eax")
    # The search-block entry is also the normal end of BLOOM.
    stop = run_until(cpu, funcs_stop, (0x50C70B, BLOOM[2]), {})
    return {"accumulator": cpu.i32(counter), "roll": draw, "threshold": threshold,
            "search_requested": stop == BLOOM[2]}


def spawn(oracle, data):
    x, y = data["x"], data["y"]
    faction = FACTION_STRIDE * data["slot"]
    address = MAP + 44 * (4 * y + x // 2)
    tile = bytearray(44)
    tile[2], tile[3], tile[8] = data["occupant_slot"], data["region"], data["occupant_flags"]
    count = 0x959FD0
    words = {0x6AEF44: 4, 0x9B9594: MAP, 0x918720: BASE, 0x95D608 + faction: data["clean_mineral_modifier"],
             count: data["vehicle_count"]}
    records = [(address, tile), (BASE + 6, bytes([data["population"]])),
               (0x95E320 + faction + data["region"], bytes([data["region_bases"]]))]
    stack = {SP + 0x38: x // 2, SP + 0x30: x, SP + 0x1C: y, SP + 0x14: faction,
             SP + 0x2C: data["prior_spawns"]}
    bypass, request = 0x50C2A1, 0x50C280
    cpu = machine(oracle, (SPAWN, RESERVE), words, records=records, stack_fields=stack,
                  writable=word_ranges([count]), stops=(bypass, RESERVE[2], SPAWN[2]))
    # Observe any entry into the Classic CRT random service during this interval.
    # An unexpected call outside the verified block set also fails the fixture.
    draws = []
    cpu.cpu.hook_add(cpu.uc.UC_HOOK_CODE, lambda *_: draws.append(True), begin=0x660A8D, end=0x660A8D)
    stop = run_until(cpu, SPAWN[1], (bypass, request), {"ESP": SP, "ESI": faction})
    result = {"requested": None, "random_draw_used": bool(draws), "pool_result": None,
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
    words = {0x9B8AF8: 8, 0x9B8AFC: 8, 0x6AEF44: 4, 0x9B9594: MAP, SEA_LEVEL: data["sea_level"],
             0x959FDC: 2, 0x9BA7D0: 0, 0x917624: 0}
    funcs = (SHORE, ALT_SET, LANDMARK, BASE_AT, VEH_AT, STACK_FIX)
    cpu = machine(oracle, funcs, words, records=[(address, tile), pe_data(oracle, 0x6AEFA0, 28)],
                  writable=[(address, address + 44), (0x917624, 0x917628)])
    cpu.run(SHORE[1], SHORE[2], {"esp": SP, "ebp": y, "esi": x})
    final = cpu.read(address, 44)
    return {"band": final[0] >> 5, "climate_low_bits": final[0] & 31, "contour": final[1],
            "rocky_flags": final[5], "items": struct.unpack_from("<I", final, 8)[0],
            "visible_items": list(struct.unpack_from("<7I", final, 16)), "draw_state": cpu.i32(0x917624)}


def pearls(oracle, data):
    recipient = data["recipient"]
    balance = 0x95D3C8 + FACTION_STRIDE * recipient
    vehicles = bytearray(52 * 2)
    struct.pack_into("<IHH", vehicles, 4, data["life_state_bit"] << 8, data["life_flags"] << 3,
                     data["prototype"])
    vehicles[14], vehicles[66] = data["defeated_owner"], data["killer_owner"]
    words = {0x959FDC: data["turn"], balance: data["credits"],
             0x95D410 + FACTION_STRIDE * recipient: data["planet"],
             0x95D43C + FACTION_STRIDE * recipient: data["planet"]}
    tally = CALLER_SP + 0x70
    stack = {SP + 0x24: tally, tally: data["prior_tally"],
             CALLER_SP + 0x40: data["apply_credit"], CALLER_SP + 0x9C: FACTION_STRIDE * recipient}
    funcs = (HUSKS, MORALE, LIFE, CREDIT)
    cpu = machine(oracle, funcs, words, records=[(VEHICLES, vehicles)], stack_fields=stack,
                  writable=word_ranges([balance]), stops=(CREDIT[2], 0x51F4BF))
    grades = []
    cpu.cpu.hook_add(cpu.uc.UC_HOOK_CODE, lambda *_: grades.append(cpu.reg("eax")),
                     begin=0x51A130, end=0x51A130)
    cpu.run(HUSKS[1], HUSKS[2], {"esp": SP, "ebx": 0, "edi": 0, "eax": 1})
    # The first stop is immediately before the refresh call; the other is the
    # caller's bypass after the refresh and map redraw block.
    run_until(cpu, CREDIT[1], (CREDIT[2], 0x51F4BF), {"ESP": CALLER_SP})
    return {"lifecycle": grades[0] if grades else None, "tally": cpu.i32(tally), "credits": cpu.i32(balance)}


def observe(oracle, data):
    return {"schedule": schedule, "council": council, "warming": warming,
            "bloom_gate": bloom_gate, "spawn": spawn, "shoreline": shoreline, "pearls": pearls}[data["operation"]](oracle, data)
