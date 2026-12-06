"""Generate synthetic Progenitor generator and Council convening worlds."""

from itertools import product
import json
from pathlib import Path

from smax_expansion.alien_original import ALGORITHM, SLOTS


def generate():
    cases = []

    def add(identity, values):
        cases.append({"id": identity, "algorithm": ALGORITHM, "input": values})

    def census(identity, mask, minimum, bases):
        add(identity, {"operation": "generators", "alien_mask": mask,
                       "minimum_population": minimum, "bases": bases})

    full_contacts = [254 ^ (1 << slot) for slot in SLOTS]

    def council(identity, **changes):
        values = {"operation": "convene", "alien_mask": 0, "living_mask": 254,
                  "human_mask": 2, "current_player": 1, "guild_owner": 0,
                  "disable_council": False, "editor": False, "omniscient": False,
                  "sunspot_turns": 0, "pbem": False, "session_pending": False, "multiplayer": False,
                  "commlink_masks": full_contacts.copy(), "alternate_contact_masks": [0] * 7}
        add(identity, values | changes)

    # Every ALIEN flag combination in a world with installations on both
    # sides of the population cutoff, plus two neighbors of the generator bit.
    bases = [[slot, pop, flags] for slot in SLOTS for pop, flags in ((9, 2), (10, 3), (11, 5))]
    for mask in range(0, 256, 2):
        census(f"generator-roster-{mask:02x}", mask, 10, bases)

    # Exhaustively install/remove the generator at eight positions; off bits
    # carry the adjacent facilities in two different packed bytes.
    for pattern in range(256):
        bases = []
        for i, (owner, pop) in enumerate(((1, 9), (7, 10), (1, 10), (4, 11),
                                          (7, 9), (1, 11), (4, 10), (7, 127))):
            flags = (1 if i % 2 else 4) | (2 if pattern & (1 << i) else 0)
            bases.append([owner, pop, flags])
        census(f"generator-sites-{pattern:02x}", 146, 10, bases)

    # Move the query boundary through populations 1, 10, 127 and above
    # byte range, rotating domestic, foreign and human bases among all slots.
    for minimum, first, flags in product((1, 2, 9, 10, 11, 126, 127, 128, 999), SLOTS, range(8)):
        sibling = first % 7 + 1
        human = sibling % 7 + 1
        bases = [[first, min(127, max(1, minimum + delta)), flags] for delta in (-1, 0, 1)]
        bases.extend([[sibling, 10, 2], [human, 127, 2], [first, 1, 2]])
        census(f"generator-boundary-{minimum}-f{first}-bits{flags}", (1 << first) | (1 << sibling), minimum, bases)

    census("generator-empty", 254, 10, [])
    census("generator-24-sites", 128, 10, [[7, pop, 2] for pop in range(1, 25)])

    # Missing directed contacts meet every assignment of ALIEN flags.
    rings = [1 << (slot % 7 + 1) for slot in SLOTS]
    for mask, network in product(range(0, 256, 2), ("empty", "except-next", "complete")):
        contacts = {"empty": [0] * 7, "except-next": [m ^ gap for m, gap in zip(full_contacts, rings)],
                    "complete": full_contacts}[network]
        council(f"convene-roster-{mask:02x}-{network}", alien_mask=mask, commlink_masks=contacts)

    # Exactly one missing link. Either treaty bit (or both) may be set in
    # that direction. Vary whether the rival exists, is alien, or owns the Guild.
    for owner, target in product(SLOTS, repeat=2):
        if owner == target:
            continue
        target_bit = 1 << target
        contacts = full_contacts.copy()
        contacts[owner - 1] ^= target_bit
        alt = [0] * 7
        alt[owner - 1] = target_bit
        for label, change in (
                ("missing", {}), ("alternate", {"alternate_contact_masks": alt}),
                ("both", {"commlink_masks": full_contacts, "alternate_contact_masks": alt}),
                ("extinct", {"living_mask": 254 ^ target_bit}), ("alien", {"alien_mask": target_bit}),
                ("domestic-guild", {"guild_owner": owner}), ("foreign-guild", {"guild_owner": target})):
            council(f"convene-link-f{owner}-to{target}-{label}", **({"commlink_masks": contacts} | change))

    # Mixed human-controlled/AI participants, editor visibility, PBEM and
    # session blocks. A sparse contact graph makes permission changes visible.
    for player, control, flags in product((1, 7), (0, 2, 128, 130, 254), range(32)):
        council(f"convene-mode-player{player}-humans{control:02x}-{flags:02x}",
                current_player=player, human_mask=control, alien_mask=8, commlink_masks=[0] * 7,
                disable_council=bool(flags & 1), editor=bool(flags & 2), omniscient=bool(flags & 4),
                multiplayer=bool(flags & 8), pbem=bool(flags & 16), session_pending=True)

    for guild, sunspots, pbem, pending in product((0, 2, 7), (0, 1, 99), (False, True), (False, True)):
        if not any((guild, sunspots, pbem, pending)):
            continue  # included in the alien roster sweep
        council(f"convene-block-guild{guild}-spots{sunspots}-{int(pbem)}{int(pending)}",
                guild_owner=guild, sunspot_turns=sunspots, pbem=pbem, session_pending=pending,
                commlink_masks=[0] * 7, alien_mask=128)

    return {"version": 1, "name": "Progenitor subspace-generator census and Council convening",
            "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "smax-expansion-alien.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
