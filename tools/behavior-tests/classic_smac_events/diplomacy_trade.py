"""Classic SMAC trade fixture and observation boundaries."""

import struct

from classic_smac.core import FACTION_STRIDE, TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from unicorn_runtime import ProbeError


ALGORITHM = "diplomacy.negotiated_trade.v1"
TECH_ANALYSIS = 0x5539E0
BUY_TECH = 0x5555F0
ENERGY_TRADE = 0x555B70
ENERGY_VALUE = 0x54F1F0
PROPOSE_MAPS = 0x55BC00
PARSE_NUMS = 0x9C39A4
STATUS = 0x95D1C0
ENERGY = 0x95D3C8
RANK = 0x95D1AC
TECH_RANK = 0x95D504
LOAN = 0x95D26C
PAYMENT = 0x95D28C
PATIENCE = 0x95D260
MAP_HISTORY = 0x95D374
RNG = 0x9C3974
# Storage in unused vehicle rows. There are no live vehicles in this fixture.
SCRATCH = 0x995400
MAP_TILES = SCRATCH + 0x1000
TRADE_SLOTS = (
    (0x949720, 0x9494A0), (0x94971C, 0x949494),
    (0x949730, 0x9494A4), (0x94972C, 0x949498),
    (0x949728, 0x94948C), (0x949724, 0x949488),
)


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
        runtime.add_stub(0x5D7230, self.dialog, argument_count=4, callee_pops=False)
        runtime.add_stub(0x5286E0, self.refresh, argument_count=1, callee_pops=True)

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
    for address in (0x96E6B4, 0x96E6E4, 0x96E8C4, 0x96E8F4, 0x96EA14, 0x96EA44,
                    0x96EE64, 0x96EF24, 0x96F194, 0x95A098):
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
    for address in (0x949308, 0x959FD0, 0x959FD4):
        put(r, address, 0)
    r.write(PARSE_NUMS, struct.pack("<3i", -1, -1, -1))
    put(r, 0x9430D4, 0)
    put(r, 0x959FDC, v.get("turn", 1))
    for key, base, directed in (("rank", RANK, False), ("tech_rank", TECH_RANK, False),
                                ("energy", ENERGY, False), ("status", STATUS, True),
                                ("balance", LOAN, True), ("payment", PAYMENT, True),
                                ("commerce", 0x95D4AC, False), ("history", MAP_HISTORY, False)):
        if key not in v:
            continue
        for (a, b), value in zip(parties, v[key], strict=True):
            put(r, base + a * FACTION_STRIDE + (4 * b if directed else 0), value)
    patience_address = PATIENCE + second * FACTION_STRIDE + first
    r.write(patience_address, struct.pack("<b", v.get("patience", 0)))
    if "rival" in v:
        r.write(0x95A4CC + second * 0x59C, v["rival"].encode("ascii") + b"\0")

    if mode == "exchange_gate":
        put(r, 0x949754, v["friction"])
        put(r, 0x9494BC, v["captured"])
        put(r, 0x949738, v["hostility"])
        # Start after caption refresh, with the two live faction arguments.
        # Both endpoints precede any popup or subsequent negotiation test.
        end = r.segment(0x556839, (0x5577DD, 0x5568F4), registers={"EBX": first, "EBP": second})
        return {"hostility_gate": {0x5577DD: "refusal", 0x5568F4: "continue"}[end]}

    output = {}
    if mode in ("exchange", "purchase", "energy"):
        rows = v.get("rows", [])
        if mode == "purchase" and v["offered"] >= 0:
            rows = [{"tech": v["offered"], "owners": v["owners"], "weights": v["weights"]}]
        tech_table(r, rows)

        put(r, 0x959FA4, 0x02000000 if v.get("no_trade") else 0)
        if mode == "exchange":
            r.cdecl(TECH_ANALYSIS, first, second)
            slots = [[get(r, tech), get(r, value)] for tech, value in TRADE_SLOTS]
            return {"offered": slots[:2], "wanted": slots[2:]}
        if mode == "purchase":
            # Use a synthetic text table for original tech label formatting.
            r.write(SCRATCH, b"Test\0")
            put(r, 0x9C159C, SCRATCH)
            put(r, 0x9C15B8, SCRATCH + 0x100)
            r.write(SCRATCH + 0x100, bytes(0xA00))
            put(r, 0x949720, v["offered"])
            put(r, 0x949730, v["wants"])
            put(r, 0x949740, v["rival_hostile"])
            output["returned"] = r.cdecl(BUY_TECH, first, second, v["counter"], int(v["high_price"]), 4)
        else:
            put(r, 0x9494B4, v["counter"])
            put(r, 0x94970C, v["reputation"])
            output["returned"] = r.cdecl(ENERGY_TRADE, first, second)
            for key, base in (("balance", LOAN), ("payment", PAYMENT)):
                output[key] = [get(r, base + a * FACTION_STRIDE + 4 * b) for a, b in parties]
            output["patience"] = int.from_bytes(r.read(patience_address, 1), "little", signed=True)
            output["rival_energy_value"] = r.cdecl(ENERGY_VALUE, v["energy"][1])
        output["energy"] = [get(r, ENERGY + a * FACTION_STRIDE) for a, _ in parties]
    else:
        put(r, 0x949754, v["friction"])
        put(r, 0x94977C, 0)
        put(r, 0x9B9594, MAP_TILES)
        put(r, 0x9B8B0C, len(v["tiles"]))
        for index, row in enumerate(v["tiles"]):
            address = MAP_TILES + 44 * index
            r.write(address, bytes(44))
            r.write(address + 4, bytes([row["visible"]]))
            r.write(address + 8, struct.pack("<I4x7I", row["items"], *row["known"]))
        r.cdecl(PROPOSE_MAPS, first, second)
        output["map_trade_flag"] = get(r, 0x94977C)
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
