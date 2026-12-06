"""Measure original diplomacy quotes, exchanges and their published terms."""

import struct

from base_lifecycle.runtime import run as run_adapter
from original import FACTION_STRIDE, TECH_OWNERS, TECH_STRIDE, TECH_TABLE, _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import ProbeError


ALGORITHM = "diplomacy.negotiated_trade.v1"
TECH_ANALYSIS = 0x53E800
BUY_TECH = 0x5401A0
ENERGY_TRADE = 0x540630
ENERGY_VALUE = 0x53A1C0
PROPOSE_MAPS = 0x545D60
PARSE_NUMS = 0x9BB598
STATUS = 0x96C9F8
ENERGY = 0x96CC00
RANK = 0x96C9E4
TECH_RANK = 0x96CD3C
LOAN = 0x96CAA4
PAYMENT = 0x96CAC4
PATIENCE = 0x96CA98
MAP_HISTORY = 0x96CBAC
RNG = 0x9BB568
# Storage in unused vehicle rows. There are no live vehicles in this fixture.
SCRATCH = 0x952A00
MAP_TILES = SCRATCH + 0x1000
TRADE_SLOTS = (
    (0x93F800, 0x93FAA4), (0x93F80C, 0x93F7EC),
    (0x93FAA8, 0x93F814), (0x93FA18, 0x93FA44),
    (0x93FA1C, 0x93FA20), (0x93FA28, 0x93F7C0),
)


def vector(values, size, low, high, name):
    if not isinstance(values, list) or len(values) != size:
        raise ProtocolError(f"{name} must contain {size} entries")
    for x in values:
        _integer(x, low, high, name)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported negotiation contract")
    v = case["input"]
    mode = v.get("mode") if isinstance(v, dict) else None
    common = {"mode", "first", "second", "seed"}
    if mode == "purchase":
        _fields(v, common | {"turn", "owners", "offered", "weights", "energy", "status", "tech_rank",
                             "rank", "high_price", "rival_hostile", "counter", "rival", "wants"})
        _integer(v["owners"], 0, 254, "owners")
        if v["owners"] & 1:
            raise ProtocolError("ownership requires playable faction bits")
        for key in ("offered", "wants"):
            _integer(v[key], -1, 88, key)
        vector(v["weights"], 4, 0, 9, "weights")
        for key in ("high_price", "rival_hostile"):
            if type(v[key]) is not bool:
                raise ProtocolError(f"expected boolean {key}")
        if v["rival"] not in ("UNIV", "OTHER"):
            raise ProtocolError("unknown purchase profile")
        if type(v["counter"]) is not int or v["counter"] not in (1, 4, 5):
            raise ProtocolError("unknown purchase counterproposal")
    elif mode == "exchange_gate":
        _fields(v, common | {"friction", "status", "captured", "hostility", "rival"})
        _integer(v["friction"], -20, 32, "friction")
        _integer(v["captured"], 0, 3, "captured")
        _integer(v["hostility"], 0, 4, "hostility")
        if v["rival"] not in ("OTHER", "UNIV"):
            raise ProtocolError("unknown negotiation profile")
    elif mode == "exchange":
        _fields(v, common | {"turn", "rows", "no_trade"})
        if type(v["no_trade"]) is not bool:
            raise ProtocolError("expected boolean no_trade")
        if not isinstance(v["rows"], list) or len(v["rows"]) > 8:
            raise ProtocolError("at most eight synthetic technologies")
        seen = set()
        for row in v["rows"]:
            _fields(row, {"tech", "owners", "weights"})
            _integer(row["tech"], 0, 88, "tech")
            _integer(row["owners"], 0, 254, "owners")
            if row["tech"] in seen or row["owners"] & 1:
                raise ProtocolError("invalid or duplicate technology row")
            seen.add(row["tech"])
            vector(row["weights"], 4, 0, 9, "weights")
    elif mode == "energy":
        _fields(v, common | {"turn", "energy", "status", "commerce", "rank", "tech_rank", "balance",
                             "payment", "patience", "reputation", "counter", "rival", "choice"})
        if type(v["counter"]) is not int or v["counter"] not in (1, 4, 6):
            raise ProtocolError("unknown energy counterproposal")
        if v["rival"] not in ("MORGAN", "OTHER"):
            raise ProtocolError("unknown energy profile")
        _integer(v["choice"], 0, 1, "choice")
        vector(v["balance"], 2, 0, 100000, "balance")
        vector(v["payment"], 2, 0, 10000, "payment")
        vector(v["commerce"], 2, 0, 8, "commerce")
        _integer(v["patience"], -5, 20, "patience")
        _integer(v["reputation"], -15, 20, "reputation")
    elif mode == "maps":
        _fields(v, common | {"friction", "status", "history", "patience", "tiles"})
        _integer(v["friction"], -20, 32, "friction")
        _integer(v["patience"], -5, 20, "patience")
        vector(v["history"], 2, 0, 255, "history")
        if not isinstance(v["tiles"], list) or not 1 <= len(v["tiles"]) <= 8:
            raise ProtocolError("expected one to eight synthetic map tiles")
        for row in v["tiles"]:
            _fields(row, {"visible", "items", "known"})
            _integer(row["visible"], 0, 255, "visible")
            _integer(row["items"], 0, 0xFFFFFFFF, "items")
            vector(row["known"], 7, 0, 0xFFFFFFFF, "known")
    else:
        raise ProtocolError("unknown negotiation mode")
    for key in ("first", "second"):
        _integer(v[key], 1, 7, key)
    if v["first"] == v["second"]:
        raise ProtocolError("the parties must differ")
    _integer(v["seed"], 0, 0xFFFFFFFF, "seed")
    if "turn" in v:
        _integer(v["turn"], 1, 1000, "turn")
    for key, high in (("rank", 7), ("tech_rank", 200), ("status", 0xFFFFFFFF), ("energy", 100000)):
        if key in v:
            vector(v[key], 2, 0, high, key)
    return v


def put(r, address, value):
    r.write(address, struct.pack("<I", value & 0xFFFFFFFF))


def get(r, address, signed=True):
    return int.from_bytes(r.read(address, 4), "little", signed=signed)


class Presentation:
    """Supply only the user's modal choice and the display refresh boundary."""

    def __init__(self, runtime):
        self.runtime = runtime
        self.events = []
        self.choice = 0
        runtime.add_stub(0x5BF7D0, self.dialog, argument_count=4, callee_pops=False)
        runtime.add_stub(0x514880, self.refresh, argument_count=1, callee_pops=True)

    def dialog(self, _this, args):
        data = self.runtime.read(args[0], 64)
        if b"\0" not in data:
            raise ProbeError("unterminated negotiation dialog key")
        self.events.append({"dialog": data.split(b"\0", 1)[0].decode("ascii"),
                            "numbers": list(struct.unpack("<3i", self.runtime.read(PARSE_NUMS, 12)))})
        return self.choice

    def refresh(self, _this, args):
        self.events.append({"console_refresh": args[0]})
        return 0


def tech_table(r, rows):
    table = bytearray(89 * TECH_STRIDE)
    owners = bytearray(89)
    for tech in range(89):
        struct.pack_into("<ii", table, tech * TECH_STRIDE + 36, -2, -2)
    for row in rows:
        t = row["tech"]
        struct.pack_into("<4i2i", table, t * TECH_STRIDE + 20, *row["weights"], -1, -1)
        owners[t] = row["owners"]
    r.write(TECH_TABLE, bytes(table))
    r.write(TECH_OWNERS, bytes(owners))
    # No special facilities or projects are unlocked by a selected row.
    for address in (0x9A4DEC, 0x9A4E1C, 0x9A4FFC, 0x9A502C, 0x9A514C, 0x9A517C,
                    0x9A5B6C, 0x9A5C2C, 0x9A5E9C, 0x9A6590):
        put(r, address, -1)


def observe(r, v):
    if not hasattr(r, "trade_presentation"):
        r.trade_presentation = Presentation(r)
    presentation = r.trade_presentation
    presentation.events = []
    presentation.choice = v.get("choice", 0)
    first, second = v["first"], v["second"]
    parties = ((first, second), (second, first))
    mode = v["mode"]
    put(r, RNG, v["seed"])
    for address in (0x93F660, 0x9A64C8, 0x9A64CC):
        put(r, address, 0)
    r.write(PARSE_NUMS, struct.pack("<3i", -1, -1, -1))
    put(r, 0x939284, 0)
    put(r, 0x9A64D4, v.get("turn", 1))
    for key, base, directed in (("rank", RANK, False), ("tech_rank", TECH_RANK, False),
                                ("energy", ENERGY, False), ("status", STATUS, True),
                                ("balance", LOAN, True), ("payment", PAYMENT, True),
                                ("commerce", 0x96CCE4, False), ("history", MAP_HISTORY, False)):
        if key not in v:
            continue
        for (a, b), value in zip(parties, v[key], strict=True):
            put(r, base + a * FACTION_STRIDE + (4 * b if directed else 0), value)
    patience_address = PATIENCE + second * FACTION_STRIDE + first
    r.write(patience_address, struct.pack("<b", v.get("patience", 0)))
    if "rival" in v:
        r.write(0x946A54 + second * 0x59C, v["rival"].encode("ascii") + b"\0")

    if mode == "exchange_gate":
        put(r, 0x93FA74, v["friction"])
        put(r, 0x93FA2C, v["captured"])
        put(r, 0x93FA60, v["hostility"])
        # Start after caption refresh, with the two live faction arguments.
        # Both endpoints precede any popup or subsequent negotiation test.
        end = r.segment(0x541184, (0x542097, 0x541218), registers={"EBX": first, "ESI": second})
        return {"hostility_gate": {0x542097: "refusal", 0x541218: "continue"}[end]}

    output = {}
    if mode in ("exchange", "purchase", "energy"):
        rows = v.get("rows", [])
        if mode == "purchase" and v["offered"] >= 0:
            rows = [{"tech": v["offered"], "owners": v["owners"], "weights": v["weights"]}]
        tech_table(r, rows)
        put(r, 0x9A6488, 1)  # expansion enabled
        put(r, 0x9A649C, 0x02000000 if v.get("no_trade") else 0)
        if mode == "exchange":
            r.cdecl(TECH_ANALYSIS, first, second)
            slots = [[get(r, tech), get(r, value)] for tech, value in TRADE_SLOTS]
            return {"offered": slots[:2], "wanted": slots[2:]}
        if mode == "purchase":
            # Use a synthetic text table for original tech label formatting.
            r.write(SCRATCH, b"Test\0")
            put(r, 0x9B90DC, SCRATCH)
            put(r, 0x9B90F8, SCRATCH + 0x100)
            r.write(SCRATCH + 0x100, bytes(0xA00))
            put(r, 0x93F800, v["offered"])
            put(r, 0x93FAA8, v["wants"])
            put(r, 0x93FA3C, v["rival_hostile"])
            output["returned"] = r.cdecl(BUY_TECH, first, second, v["counter"], int(v["high_price"]), 4)
        else:
            put(r, 0x93FAB0, v["counter"])
            put(r, 0x93FA78, v["reputation"])
            output["returned"] = r.cdecl(ENERGY_TRADE, first, second)
            for key, base in (("balance", LOAN), ("payment", PAYMENT)):
                output[key] = [get(r, base + a * FACTION_STRIDE + 4 * b) for a, b in parties]
            output["patience"] = int.from_bytes(r.read(patience_address, 1), "little", signed=True)
            output["rival_energy_value"] = r.cdecl(ENERGY_VALUE, v["energy"][1])
        output["energy"] = [get(r, ENERGY + a * FACTION_STRIDE) for a, _ in parties]
    else:
        put(r, 0x93FA74, v["friction"])
        put(r, 0x93FAD8, 0)
        put(r, 0x94A30C, MAP_TILES)
        put(r, 0x949884, len(v["tiles"]))
        for index, row in enumerate(v["tiles"]):
            address = MAP_TILES + 44 * index
            r.write(address, bytes(44))
            r.write(address + 4, bytes([row["visible"]]))
            r.write(address + 8, struct.pack("<I4x7I", row["items"], *row["known"]))
        r.cdecl(PROPOSE_MAPS, first, second)
        output["map_trade_flag"] = get(r, 0x93FAD8)
        output["history"] = [get(r, MAP_HISTORY + a * FACTION_STRIDE, False) for a, _ in parties]
        output["patience"] = int.from_bytes(r.read(patience_address, 1), "little", signed=True)
        output["tiles"] = []
        for index in range(len(v["tiles"])):
            address = MAP_TILES + 44 * index
            output["tiles"].append({"visible": r.read(address + 4, 1)[0],
                                    "known": list(struct.unpack("<7I", r.read(address + 16, 28)))})
    output["events"] = presentation.events
    output["final_seed"] = get(r, RNG, False)
    return output


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, validate_case, observe))
