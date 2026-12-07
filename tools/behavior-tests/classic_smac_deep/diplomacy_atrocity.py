"""Classic two-party atrocity state at return or the sanction-notice call."""

import struct

from classic_smac.combat import FACTION_RULE_STRIDE, FACTION_STRIDE
from classic_smac.runtime import IMAGE_BASE
from classic_smac_deep.diplomacy_morale import PUBLISH
from classic_smac_deep.diplomacy_relations import STATUS
from economy.blocks import Blocks
from original import ProbeError


ALGORITHM = "diplomacy.classic_two_party_atrocity.v1"
ORDINARY = ("atrocity", 0x575390, 0x5758A0)
MAJOR = ("major_atrocity", 0x5758A0, 0x575BF7)
REPUTATION = ("reputation", 0x54F130, 0x54F178)
PARSE_NUM = ("parse_num", 0x633860, 0x63387D)
FUNCTIONS = (ORDINARY, MAJOR, REPUTATION, PUBLISH, PARSE_NUM)
NOTICE_CALL = 0x575881
STACK = 0x1000000
RETURN = 0x2000000


def word(value):
    return struct.pack("<I", value & 0xFFFFFFFF)


def observe(oracle, data):
    actor, victim = data["actor"], data["victim"]
    a, b = FACTION_STRIDE * actor, FACTION_STRIDE * victim
    gifts = 0x95D2D4 + a + 4 * victim
    fields = {
        "victim_status": (STATUS + b + 4 * actor, data["victim_status"]),
        "victim_agenda": (0x95D1E0 + b + 4 * actor, data["victim_agenda"]),
        "victim_player_flags": (0x95D1A8 + b, 0),
        "atrocities": (0x95D37C + a, data["atrocities"]),
        "major_atrocities": (0x95D380 + a, data["major_atrocities"]),
        "blemishes": (0x95D2CC + a, data["blemishes"]),
        "sanctions": (0x95D268 + a, data["sanctions"]),
        "notice_turns_slot": (0x9C39A4, -1),
    }
    function = ORDINARY if data["event"] == "ordinary" else MAJOR
    args = [RETURN, actor, victim]
    if function == ORDINARY:
        args.append(int(data["skip_initial_check"]))
    stack = bytearray(4096)
    sp = 0xE00
    struct.pack_into("<" + "I" * len(args), stack, sp, *args)
    mutable = [(address, word(value)) for address, value in fields.values()]
    mutable.extend(((STACK, stack), (0x9C43F8, bytes(8)), (0x9C39CC, bytes(16)),
                    (0x9C397C, bytes(16)), (0x9C0B88, bytes(32))))
    mutable.extend((0x9C39F4 + 256 * slot, bytes(4)) for slot in range(4))
    fixture = [
        *mutable, (STATUS + a + 4 * victim, word(data["actor_status"])),
        (0x95D1B0 + a, word(data["difficulty"])),
        (0x95A0C4, word(data["repeals"])), (0x95A0C8, word(data["reinstatements"])),
        (0x95A28C, word(data["sunspots"])), (0x9430D4, word(victim)),
        (0x959FF0, bytes([(1 << victim) | (int(data["actor_human"]) << actor),
                          (1 << victim) | (1 << actor), 0, 0])),
    ]
    for faction in range(1, 8):
        if faction not in (actor, victim):
            fixture.append((STATUS + FACTION_STRIDE * faction + 4 * actor, word(0)))
    for slot in (actor, victim):
        offset = FACTION_RULE_STRIDE * slot
        fixture.extend(((0x95A4C8 + offset, word(0)), (0x95A4FC + offset, b"B\0\0\0"),
                        (0x95A514 + offset, b"A\0\0\0")))
    key = 0x6AE674
    offset = key - IMAGE_BASE
    fixture.append((key, oracle.image[offset:oracle.image.index(0, offset) + 1]))
    cpu = Blocks(oracle.image, [f[1:] for f in (ORDINARY, MAJOR, PUBLISH, PARSE_NUM)],
                 fixture, [(start, start + len(value)) for start, value in mutable])
    # Stop before the first tip-window call. All other paths must return naturally.
    cpu.cpu.hook_add(cpu.uc.UC_HOOK_CODE, lambda machine, *_: machine.emu_stop(),
                     begin=NOTICE_CALL, end=NOTICE_CALL)
    cpu.cpu.reg_write(cpu.registers.UC_X86_REG_ESP, STACK + sp)
    try:
        cpu.cpu.emu_start(function[1], RETURN, timeout=1_000_000, count=10_000)
    except cpu.uc.UcError as error:
        raise ProbeError(cpu.failure or f"Classic atrocity failed at {cpu.reg('eip'):#x}: {error}") from error
    if cpu.failure or cpu.reg("eip") not in (RETURN, NOTICE_CALL):
        raise ProbeError(cpu.failure or "Classic atrocity missed both observation points")
    if cpu.reg("eip") == RETURN and cpu.reg("esp") != STACK + sp + 4:
        raise ProbeError("Classic atrocity did not restore the caller stack")
    output = {key: int.from_bytes(cpu.read(address, 4), "little", signed=key == "notice_turns_slot")
              for key, (address, _) in fields.items()}
    output["checkpoint"] = "return" if cpu.reg("eip") == RETURN else "before_sanction_notice"
    if cpu.reg("eip") == NOTICE_CALL:
        # Independent post-notice checkpoint. The callee pops four arguments.
        # Carry the observed duration and sanction balance into the original
        # sanction store, under the explicit condition that the notice closed.
        pending_turns = cpu.read(cpu.reg("esp") + 16 + 0x1C, 4)
        after_notice = Blocks(
            oracle.image, [(0x575886, 0x575898)],
            [(STACK + 0x1C, pending_turns), (fields["sanctions"][0], word(output["sanctions"]))],
            [(fields["sanctions"][0], fields["sanctions"][0] + 4)],
        )
        after_notice.run(0x575886, 0x575898, {"esp": STACK, "ebx": cpu.reg("ebx")})
        output["sanctions_after_notice"] = after_notice.i32(fields["sanctions"][0])
    output["reputation"] = oracle.execute(
        ALGORITHM, (actor, victim), ((fields["blemishes"][0], word(output["blemishes"])),
                                     (gifts, word(data["gifts"]))), function=REPUTATION)
    return output
