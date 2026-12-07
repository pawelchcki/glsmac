"""Observe victorious promotion, monolith use, retreat eligibility and stack ordering."""

import struct
from pathlib import Path

from combat_tactical import crt
from combat_tactical.checkpoints import (
    CHASSIS, CLAMP, DESIGNS, FRAME, SENTINEL, SP, STRIDE, TILES, VEHICLES,
    Checkpoints, map_data, table, word,
)
from economy.reference_runner import run_contract
from original import FACTION_STRIDE, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "combat.tactical_promotion.v1"
PROMOTE = ("promote", 0x5062B0, 0x50648B)
WANT = ("want_monolith", 0x579F80, 0x579FE6)
MONOLITH = ("monolith", 0x57A050, 0x57A659)
RETREAT = ("battle_fight_2 retreat eligibility", 0x508C99, 0x508E30)
REORDER = ("veh_promote", 0x5C0260, 0x5C02CE)
MORALE = ("morale_veh", 0x5C0E40, 0x5C1143)
FUNCTIONS = (
    PROMOTE, WANT, MONOLITH, RETREAT, REORDER, MORALE, CLAMP,
    ("battle_fight_2 headless rounds and escape search", 0x5090D7, 0x50964A),
    ("battle_fight_2 relocate defender", 0x509923, 0x509980),
    ("zoc_move", 0x5C8D40, 0x5C8D96), ("zoc_sea", 0x5C8BA0, 0x5C8D36),
    ("goody_at", 0x592140, 0x592248), ("stack_put", 0x5B8AF0, 0x5B8B5D),
    ("stack_veh (single combatant)", 0x5B8EE0, 0x5B8F41),
    ("stack_veh relocation", 0x5B94D8, 0x5B94F5), ("veh_cargo", 0x5C1760, 0x5C17C4),
    ("facility bitfield", 0x50BA00, 0x50BA27), ("has_abil", 0x5BF1F0, 0x5BF310),
    ("speed", 0x5C1540, 0x5C1752), ("speed_proto", 0x5C13B0, 0x5C1532),
    ("reset movement", 0x5C1D20, 0x5C1D42), ("draw_tile", 0x46AF40, 0x46AF86),
    ("morale label wrapper", 0x4B43C0, 0x4B43DA), ("morale label", 0x4B3FD0, 0x4B43BF),
    ("base_at", 0x4E3A50, 0x4E3B7F), ("text pool", 0x6169A0, 0x6169BB),
    ("parse_says", 0x625EC0, 0x625F1A), ("string append", 0x645470, 0x645550),
    ("update faction tile view", 0x591E50, 0x591E82),
    ("remove goal", 0x579E70, 0x579F73), ("stack_check", 0x5B9580, 0x5B9BB8),
    ("veh_lift", 0x5BFFA0, 0x5C007F), ("veh_drop", 0x5C0080, 0x5C019C),
    ("veh_at", 0x5BFE90, 0x5BFF9E), ("owner_set", 0x591B10, 0x591B48),
    ("bit_set", 0x591D60, 0x591DA2), *crt.FUNCTIONS,
)
BASE = 0x97D040
WEAPON = 0x94AE68
ARMOR = 0x94F280
MASK_UPGRADED = 0x100
HOME_PROFILES = ("none", "plain", "creche", "riot", "riot_creche")
# Chassis movement points and triad for the declared synthetic designs.
CHASSIS_PROFILES = {"infantry": (1, 0), "speeder": (2, 0), "hovertank": (3, 0),
                    "foil": (4, 1), "cruiser": (6, 1), "needlejet": (8, 2)}
PLANS = {"combat": 1, "transport": 7, "colony": 8, "artifact": 12}
WEAPONS = {"conventional": 4, "psi": -1, "unarmed": 0}
TERRAIN = {"open": 0, "base": 1, "bunker": 0x800, "airbase": 0x40000}
PROJECTS = ("absent", "own", "rival")
LIFT = (0x9B2278, 0x9B2280, 0x9B2284)


def choice(values, name, options):
    value = values[name]
    if not isinstance(value, str) or value not in options:
        raise ProtocolError(f"unsupported {name}: {value!r}")


def boolean(values, name):
    if type(values[name]) is not bool:
        raise ProtocolError(f"expected boolean {name}")


def validate(values):
    action = values.get("action")
    if action in ("promote", "monolith"):
        common = {"action", "morale", "social", "faction_morale", "home", "weapon", "seed"}
        if action == "promote":
            _fields(values, common | {"plan", "missile", "armor", "command_nexus", "citizens_defense"})
            choice(values, "plan", PLANS)
            boolean(values, "missile")
            _integer(values["armor"], 1, 8, "armor")
            for project in ("command_nexus", "citizens_defense"):
                choice(values, project, PROJECTS)
        else:
            _fields(values, common | {"already_upgraded", "damage", "visited", "turn"})
            boolean(values, "already_upgraded")
            boolean(values, "visited")
            _integer(values["damage"], 0, 9, "damage")
            _integer(values["turn"], 0, 999, "turn")
        _integer(values["morale"], 0, 6, "morale")
        _integer(values["social"], -4, 4, "social")
        _integer(values["faction_morale"], -3, 3, "faction_morale")
        _integer(values["seed"], 0, 0xFFFFFFFF, "seed")
        choice(values, "home", HOME_PROFILES)
        choice(values, "weapon", WEAPONS)
    elif action == "retreat":
        _fields(values, {"action", "attacker", "defender", "reactor", "damage", "weapon",
                         "hold", "state_40", "jammer", "wave", "terrain", "stack_size", "combat_type"})
        for role in ("attacker", "defender"):
            choice(values, role, CHASSIS_PROFILES)
        for flag in ("hold", "state_40", "jammer", "wave"):
            boolean(values, flag)
        choice(values, "terrain", TERRAIN)
        choice(values, "weapon", WEAPONS)
        _integer(values["reactor"], 1, 4, "reactor")
        _integer(values["damage"], 0, 10 * values["reactor"] - 1, "damage")
        _integer(values["stack_size"], 1, 3, "stack_size")
        _integer(values["combat_type"], 0, 3, "combat_type")
    elif action == "withdrawal":
        _fields(values, {"action", "obstacle", "blocked", "defender", "damage", "offense_strength",
                         "defense_strength", "seed"})
        choice(values, "obstacle", ("water", "supply_pod", "fungus"))
        choice(values, "defender", ("infantry", "speeder", "hovertank"))
        _integer(values["blocked"], 0, 7, "blocked")
        _integer(values["damage"], 0, 9, "damage")
        for key in ("offense_strength", "defense_strength"):
            _integer(values[key], 1, 100, key)
        _integer(values["seed"], 0, 0xFFFFFFFF, "seed")
    elif action == "stack_order":
        _fields(values, {"action", "order", "selected"})
        order = values["order"]
        if (not isinstance(order, list) or not 1 <= len(order) <= 4
                or any(type(i) is not int for i in order) or sorted(order) != list(range(len(order)))):
            raise ProtocolError("stack order must be a permutation of the declared vehicle slots")
        _integer(values["selected"], 0, len(order) - 1, "selected")
    else:
        raise ProtocolError("unsupported promotion suite action")


def vehicle(slot, *, x=0, y=0, owner=1, morale=2, damage=0, state=0, home=-1,
            order=0, next_id=-1, prev_id=-1):
    row = bytearray(STRIDE)
    struct.pack_into("<hhI", row, 0, x, y, state)
    struct.pack_into("<h", row, 10, slot + 2)
    row[14], row[16], row[17], row[36] = owner, damage, order, morale
    struct.pack_into("<hhh", row, 46, home, next_id, prev_id)
    return VEHICLES + slot * STRIDE, row


def design(slot, *, chassis="infantry", plan="combat", weapon="conventional", armor=1,
           reactor=1, abilities=0, missile=False):
    speed, triad = CHASSIS_PROFILES[chassis]
    row = bytearray(STRIDE)
    struct.pack_into("<I", row, 32, abilities)
    row[36:40] = bytes([slot, slot, slot, reactor])
    row[42] = PLANS[plan]
    return [(DESIGNS + (slot + 2) * STRIDE, row),
            (CHASSIS - 1 + 144 * slot, bytes([speed, triad, 0, 0, 0, missile])),
            (WEAPON + 16 * slot, bytes([WEAPONS[weapon] & 255, 0, 0])),
            (ARMOR + 16 * slot, bytes([armor]))]


def faction(owner, social=0, bonus=0):
    return [(0x96CC68 + owner * FACTION_STRIDE, word(social)),
            (0x946F28 + owner * 0x59C, word(bonus)), (0x946F58 + owner * 0x59C, word(0))]


def tiles(items, owner=1, second=0, sea=False, second_sea=False):
    data = bytearray((bytes([96, 64, 15, 1, 255, 0, 0, 255]) + bytes(36)) * 8)
    data[2], data[46] = owner, 2 if second else 15
    if sea:
        data[0] = 32
    if second_sea:
        data[44] = 32
    struct.pack_into("<I", data, 8, items)
    struct.pack_into("<I", data, 52, second)
    return map_data(4, 4, data)


def read_unit(cpu):
    return dict(morale=cpu.u8(VEHICLES + 36), damage=cpu.u8(VEHICLES + 16),
                state=cpu.i32(VEHICLES + 4), movement_spent=cpu.u8(VEHICLES + 40))


def call(cpu, function, args):
    # Reuse the same machine and preserve the previous call's observed world changes.
    cpu.cpu.mem_write(SP, b"".join(word(n) for n in (SENTINEL, *args)))
    cpu.until(function[1], {SENTINEL}, {"esp": SP, "ebp": FRAME})
    if cpu.reg("esp") != SP + 4:
        raise ProbeError(f"{function[0]} returned with invalid stack")
    return cpu.reg("eax")


def label_fixture():
    # Synthetic ASCII names let the original formatter finish on nonlocal visits.
    pool = 0x03011000
    names = bytearray(7 * 16)
    pointers = bytearray(7 * 8)
    for level in range(7):
        name = f"morale{level}".encode("ascii")
        names[level * 16:level * 16 + len(name)] = name
        struct.pack_into("<II", pointers, level * 8, pool + level * 16, pool + level * 16)
    return [(0x952328, pointers), (pool, names), (0x9B90DC, word(pool)),
            (0x9B90E4, word(len(names))), (0x9BBFEC, bytes(8)),
            (0x96CC3C + FACTION_STRIDE, word(0)),
            (0x682820, b" \0\0\0"), (0x682E98, b")\0\0\0(\0\0\0"),
            (0x6874C8, b"-\0\0\0\0\0\0\0+\0\0\0+\0\0\0")]


def install_char_lower(cpu):
    # The verified call imports USER32 CharLowerA. Only the caller's initialized
    # ASCII parse buffer is in scope. All game decisions run before/after this ABI.
    def lower(machine, address, size, _):
        esp = cpu.reg("esp")
        if cpu.i32(esp) != 0x9BB5E8:
            cpu._stop("unexpected CharLowerA buffer")
            return
        data = cpu.read(0x9BB5E8, 256)
        label, terminator, _ = data.partition(b"\0")
        if not terminator or not label.isascii():
            cpu._stop("unsupported non-ASCII or unterminated CharLowerA input")
            return
        machine.mem_write(0x9BB5E8, label.lower() + terminator)
        machine.reg_write(cpu.registers.UC_X86_REG_EAX, 0x9BB5E8)
        machine.reg_write(cpu.registers.UC_X86_REG_ESP, esp + 4)
        machine.reg_write(cpu.registers.UC_X86_REG_EIP, address + size)

    cpu.cpu.hook_add(cpu.uc.UC_HOOK_CODE, lower, begin=0x57A4E9, end=0x57A4E9)


def unit_action(oracle, values):
    home = values["home"]
    is_monolith = values["action"] == "monolith"
    base = bytearray(308)
    base[4] = 1
    base[140] = 4 if home in ("creche", "riot_creche") else 0
    base[48] = 2 if home in ("riot", "riot_creche") else 0
    state = MASK_UPGRADED if values.get("already_upgraded") else 0
    controls = [
        vehicle(0, morale=values["morale"], damage=values.get("damage", 0), state=state,
                home=-1 if home == "none" else 0),
        *design(0, plan=values.get("plan", "combat"), weapon=values["weapon"],
                armor=values.get("armor", 1), missile=values.get("missile", False)),
        *faction(1, values["social"], values["faction_morale"]),
        (BASE, base), (BASE + 308 + 4, bytes([2])), (0x939284, word(2)),
        (0x9A64E8, word(1 << 2)), *crt.fixture(values["seed"]),
    ]
    writable = [(VEHICLES + 36, VEHICLES + 37), *crt.MUTABLE]
    if is_monolith:
        controls.extend(label_fixture())
        controls.extend(tiles(2 | 0x2000 | (0x2000000 if values["visited"] else 0)))
        controls.extend([(0x9A64D4, word(values["turn"])), (0x7D3C3C, bytes(32)),
                         (0x949738, word(3))])
        for addr, length in ((0x8C6B54, 4), (0x9BB570, 4), (0x9BB5C0, 4), (0x9BB5E8, 256), (0x9B86A0, 256)):
            controls.append((addr, bytes(length)))
            writable.append((addr, addr + length))
        writable.append((TILES + 16, TILES + 20))
        for owner in range(1, 8):
            controls.append((0x96E88C + FACTION_STRIDE * owner, b"\xff" * (25 * 16)))
        writable.extend([(VEHICLES + 4, VEHICLES + 8), (VEHICLES + 16, VEHICLES + 17),
                         (VEHICLES + 40, VEHICLES + 41), (TILES + 8, TILES + 12)])
    else:
        for name, addr in (("command_nexus", 0x9A6518), ("citizens_defense", 0x9A6528)):
            controls.append((addr, word(PROJECTS.index(values[name]) - 1)))
    cpu = Checkpoints(oracle, FUNCTIONS, controls, writable)
    crt.install(cpu)
    result = {"effective_before": call(cpu, MORALE, (0, 1, 0))}
    if is_monolith:
        result["want_before"] = call(cpu, WANT, (0,))
        install_char_lower(cpu)
        call(cpu, MONOLITH, (0,))
        result["tile_items"] = cpu.i32(TILES + 8)
        result["owner_view_items"] = cpu.i32(TILES + 16)
        result["want_after"] = call(cpu, WANT, (0,))
    else:
        call(cpu, PROMOTE, (0,))
    return dict(result, **read_unit(cpu), effective_after=call(cpu, MORALE, (0, 1, 0)),
                seed_after=struct.unpack("<I", cpu.read(crt.SEED, 4))[0])


def retreat(oracle, v):
    size = v["stack_size"]
    controls = [vehicle(0), *design(0, chassis=v["attacker"], abilities=0x200 if v["jammer"] else 0),
                *faction(1), *faction(2), (0x949738, word(3)), (0x9A653C, word(-1)),
                (0x9A65A0, word(-1)), table(oracle.image, 0x5B9BBC, 4),
                *tiles(2, second=2 | TERRAIN[v["terrain"]], sea=v["attacker"] in ("foil", "cruiser"),
                       second_sea=v["defender"] in ("foil", "cruiser"))]
    for slot in range(1, size + 1):
        controls.extend([vehicle(slot, x=2, owner=2, damage=v["damage"] if slot == 1 else 0,
                                 order=2 if v["hold"] else 0, state=0x40 if v["state_40"] else 0,
                                 next_id=slot + 1 if slot != size else -1, prev_id=slot - 1 if slot != 1 else -1),
                         *design(slot, chassis=v["defender"], weapon=v["weapon"], reactor=v["reactor"],
                                 abilities=0x2000000 if v["wave"] else 0)])
    frame = [(-4, 0), (-0x18, 1), (-0x20, 0 if v["terrain"] == "base" else -1),
             (0x10, 2), (0x14, 0), (0x18, v["combat_type"])]
    cpu = Checkpoints(oracle, FUNCTIONS, controls, locals_=frame)
    speeds = []
    for address in (0x508CAB, 0x508CB5):
        cpu.watch[address] = lambda: speeds.append(cpu.reg("eax"))
    cpu.until(RETREAT[1], {RETREAT[2]}, {"ebx": STRIDE, "esi": 0})
    return {"defender_speed": speeds[0], "attacker_speed": speeds[1],
            "withdrawal_damage_countdown": cpu.frame(-0x24)}


def withdrawal(oracle, v):
    # The attacker is west of the defender. Bits 0..2 identify NE, E and SE.
    width, height = 10, 8
    board = bytearray((bytes([96, 64, 15, 1, 255, 0, 0, 255]) + bytes(36)) * (width * height // 2))

    def tile(x, y):
        return 44 * (y * (width // 2) + x // 2)

    for x, owner in ((2, 1), (4, 2)):
        off = tile(x, 4)
        board[off + 2] = owner
        struct.pack_into("<I", board, off + 8, 0x100002)
    for i, (x, y) in enumerate(((5, 3), (6, 4), (5, 5))):
        if v["blocked"] & (1 << i):
            off = tile(x, y)
            if v["obstacle"] == "water":
                board[off] = 32
            else:
                items = 0x10000000 if v["obstacle"] == "supply_pod" else 0x20
                struct.pack_into("<I", board, off + 8, items)
    controls = [
        *map_data(width, height, board), *crt.fixture(v["seed"]),
        vehicle(0, x=2, y=4), vehicle(1, x=4, y=4, owner=2, damage=v["damage"]),
        *design(0), *design(1, chassis=v["defender"]), *faction(1), *faction(2),
        (0x949738, word(3)), (0x9A6554, word(-1)), (0x9A64C8, word(2)),
        (0x949878, word(0)), (0x9A649C, word(0)), (0x93F660, word(0)),
        (0x96C9F8 + 2 * FACTION_STRIDE + 4, word(0)), (0x96C9F8 + FACTION_STRIDE + 8, word(0)),
        table(oracle.image, 0x5B9BBC, 4), table(oracle.image, 0x66EF50, 32),
        table(oracle.image, 0x66EF74, 32), *((addr, word(-1)) for addr in LIFT),
    ]
    writable = [*crt.MUTABLE, *((addr, addr + 4) for addr in LIFT)]
    for slot in (0, 1):
        addr = VEHICLES + slot * STRIDE
        writable.extend([(addr, addr + 4), (addr + 16, addr + 17), (addr + 48, addr + 52)])
    for offset in range(0, len(board), 44):
        writable.extend([(TILES + offset + 2, TILES + offset + 3),
                         (TILES + offset + 8, TILES + offset + 12)])
    frame = [(-4, 0), (-8, STRIDE), (-0xC, 2), (-0x18, 1), (-0x20, -1), (-0x64, 0),
             (-0x14, v["offense_strength"]), (-0x1C, v["defense_strength"]),
             (-0x68, 1), (-0x70, 1), (-0x80, 0), (0x8, 0), (0xC, 1),
             (0x10, 4), (0x14, 4), (0x18, 0), (0x1C, 0)]
    cpu = Checkpoints(oracle, FUNCTIONS, controls, writable, locals_=frame)
    crt.install(cpu)
    cpu.until(RETREAT[1], {RETREAT[2]}, {"ebx": STRIDE, "esi": 0})
    initial_countdown = cpu.frame(-0x24)
    rounds = []

    def damaged():
        rounds.append([cpu.u8(VEHICLES + 16), cpu.u8(VEHICLES + STRIDE + 16)])

    cpu.watch[0x5091F4] = cpu.watch[0x509640] = damaged
    end = cpu.until(0x5090D7, {0x509980, 0x509983})
    units = []
    for slot in (0, 1):
        addr = VEHICLES + slot * STRIDE
        units.append(dict(position=list(struct.unpack("<hh", cpu.read(addr, 4))),
                          damage=cpu.u8(addr + 16), links=list(struct.unpack("<hh", cpu.read(addr + 48, 4)))))
    occupied = []
    for off in range(0, len(board), 44):
        if cpu.i32(TILES + off + 8) & 2:
            index = off // 44
            y, col = divmod(index, width // 2)
            occupied.append([2 * col + y % 2, y, cpu.u8(TILES + off + 2) & 15])
    return dict(initial_countdown=initial_countdown, rounds=rounds,
                checkpoint="after_relocation" if end == 0x509980 else "zero_hit_points",
                defender_moved=cpu.frame(-0x64), units=units, occupied_tiles=occupied,
                seed_after=struct.unpack("<I", cpu.read(crt.SEED, 4))[0])


def stack_order(oracle, v):
    order = v["order"]
    controls = [*tiles(2 | 0x100000), (0x9A64C8, word(len(order)))]
    for address in LIFT:
        controls.append((address, word(-1)))
    mutable = [(address, address + 4) for address in LIFT]
    mutable.extend([(TILES + 2, TILES + 3), (TILES + 8, TILES + 12)])
    for i, slot in enumerate(order):
        base = VEHICLES + slot * STRIDE
        controls.extend([vehicle(slot, morale=slot, prev_id=order[i-1] if i else -1,
                                 next_id=order[i+1] if i+1 < len(order) else -1), *design(slot)])
        mutable.extend([(base, base + 4), (base + 48, base + 52)])
    cpu = Checkpoints(oracle, FUNCTIONS, controls, mutable)
    call(cpu, REORDER, (v["selected"],))
    units = []
    for slot in range(len(order)):
        base = VEHICLES + slot * STRIDE
        units.append(dict(morale=cpu.u8(base+36), position=list(struct.unpack("<hh", cpu.read(base, 4))),
                          links=list(struct.unpack("<hh", cpu.read(base+48, 4)))))
    return dict(units=units, lift=[cpu.i32(address) for address in LIFT],
                tile_items=cpu.i32(TILES + 8), tile_owner=cpu.u8(TILES + 2) & 15)


def observe(oracle, values):
    if values["action"] == "retreat":
        return retreat(oracle, values)
    if values["action"] == "withdrawal":
        return withdrawal(oracle, values)
    if values["action"] == "stack_order":
        return stack_order(oracle, values)
    return unit_action(oracle, values)


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    raise SystemExit(run_contract(__file__, ALGORITHM, validate, observe, FUNCTIONS,
                                  [here / "crt.py", here / "checkpoints.py", here.parent / "economy/blocks.py"]))
