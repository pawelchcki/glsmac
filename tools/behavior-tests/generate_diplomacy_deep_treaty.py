"""Generate bilateral treaty, agenda and silent truce transition sequences."""

from itertools import permutations, product
import json
from pathlib import Path

from diplomacy_deep.treaty_original import ALGORITHM


def step(operation, mask=None, reverse=False):
    action = {"operation": operation, "reverse": reverse}
    if mask is not None:
        action["mask"] = mask
    return action


def build_suite():
    cases = []

    def add(name, forward, backward, actions, *, first=1, second=7, current=1, turn=64):
        cases.append({
            "algorithm": ALGORITHM, "id": name, "input": {
                "first": first, "second": second, "current": current, "turn": turn,
                "ambience": 0x21, "initial": [
                    {"status": forward, "agenda": 0xC40, "combat": 11, "spoke": -1, "reputation": 3},
                    {"status": backward, "agenda": 0xA60, "combat": -7, "spoke": 1, "reputation": -2},
                ], "steps": actions,
            },
        })

    # Cross asymmetric starting diplomatic states with both directions and
    # every primary transition. Extra bits expose collateral state changes.
    states = (0, 8, 0x30004, 0x140002, 0x02000003, 0x80008158, 0x5800000, 0xFFFFFFFF)
    for a, b, mask, op in product(range(len(states)), range(len(states)),
                                  (1, 2, 4, 8, 16, 32, 0x02000000), ("treaty_on", "treaty_off")):
        add(f"{op}-{a}-{b}-{mask}", states[a], states[b],
            [step(op, mask), step(op, mask, reverse=True)])

    for bit, operation in product(range(32), ("treaty_on", "agenda_on")):
        clear = operation.replace("_on", "_off")
        add(f"bit-{bit}-{operation}", 0xA5A50000, 0x5A5AFFFF, [
            step(operation, 1 << bit), step(clear, 1 << bit, reverse=True),
            step(operation, 1 << bit, reverse=True),
        ])

    for a, b in permutations(range(1, 8), 2):
        outsider = next(i for i in range(1, 8) if i not in (a, b))
        for current in (a, b, outsider):
            add(f"truce-{a}-{b}-player-{current}", 0x80008158, 0x02000013,
                [step("pledge_truce"), step("treaty_on", 0x02000001),
                 step("treaty_on", 0x10, reverse=True), step("pledge_truce", reverse=True)],
                first=a, second=b, current=current, turn=(1, 99, 1000)[(a + b) % 3])

    for mask, reverse in product((0, 3, 5, 0x17, 0x204, 0xC20, 0x01000001, 0x02000003, 0xFFFFFFFF),
                                 (False, True)):
        add(f"mixed-{mask}-{int(reverse)}", 0xFFFFFFFF, 0x8040,
            [step("agenda_on", mask), step("treaty_off", mask, reverse),
             step("treaty_on", mask, reverse), step("agenda_off", mask, True)])
    def evaluation(name, **v):
        cases.append({"id": name, "algorithm": ALGORITHM, "input": v})

    for first, second in permutations(range(1, 8), 2):
        for alive in (False, True):
            evaluation(f"unmet-{first}-{second}-{int(alive)}", mode="unmet_commlink",
                       first=first, second=second, alive=alive)

    for hostility, refused, spoke, forward, reverse in product(
            (0, 1), (False, True), (-1, 0, 1), (8, 10, 12), (8, 24, 0x2008)):
        evaluation(f"escalate-{hostility}-{int(refused)}-{spoke}-{forward}-{reverse}",
                   mode="escalation", hostility=hostility, refused=refused, last_spoke=spoke,
                   player_status=forward, rival_status=reverse)

    # Third-party response to an attack. Multiple eligible allies exercise
    # ordering, dead slots, disqualifying prior relationships and asymmetric pacts.
    for defender, attacker in ((1, 2), (7, 1), (2, 6)):
        other = [i for i in range(1, 8) if i not in (defender, attacker)]
        for defended, opposed, human, current, survivor in product(
            (2, 3, 0x02000003), (0, 2, 3, 16), (0, defender, attacker),
            (defender, attacker, other[1]), (False, True),
        ):
            to_def, to_atk = [0] * 7, [0] * 7
            for ally in other[:3]:
                to_def[ally - 1] = defended
                to_atk[ally - 1] = opposed
            # One potential defender with a different status than the matched group.
            to_def[other[3] - 1] = 3
            to_atk[other[3] - 1] = 8
            alive = 254 if survivor else 254 ^ (1 << other[0])
            evaluation(f"defend-{defender}-{attacker}-{defended}-{opposed}-{human}-{current}-{int(survivor)}",
                       mode="intervention", defender=defender, attacker=attacker, current=current,
                       humans=1 << human if human else 0, alive=alive, to_defender=to_def, to_attacker=to_atk)

    # Evaluate surrender eligibility inside the original negotiation check.
    defaults = dict(mode="surrender", bases=8, turn=101, military=[11, 10], rival_rank=5,
                    might=[60, 20], allies=0, rival_status=16, rival_agenda=0)
    for might, rank, military, allies in product((29, 30, 59, 60, 61, 64, 65, 66, 75),
                                                  (4, 5, 6), (9, 10, 11), (0, 1, 2)):
        evaluation(f"surrender-strength-{might}-{rank}-{military}-{allies}",
                   **(defaults | dict(might=[might, 20], rival_rank=rank, military=[military, 10],
                                     allies=allies)))
    for turn, bases, status, agenda in product((99, 100, 101, 200), (4, 5, 8),
                                              (0, 3, 16, 0x40010, 0x02000003), (0, 8)):
        if (turn, bases, status, agenda) == (101, 8, 16, 0):
            continue  # The strength matrix already includes this baseline.
        evaluation(f"surrender-context-{turn}-{bases}-{status}-{agenda}",
                   **(defaults | dict(turn=turn, bases=bases, rival_status=status, rival_agenda=agenda)))
    # Cross the two directed language technologies with a fresh or cached invitation.
    for aliens, social, progenitor in product((0, 2, 4, 6), repeat=3):
        for cached, mode, button in ((False, 0, 0), (False, 0, 1), (False, 1, 1),
                                     (True, 0, 1), (True, 1, 1)):
            evaluation(f"contact-{aliens}-{social}-{progenitor}-{int(cached)}-{mode}-{button}",
                       mode="contact", first=1, second=2, alien_mask=aliens, social_psych_owners=social,
                       progenitor_psych_owners=progenitor, caption_off=cached, initial_mode=mode,
                       button=button)
    return {"version": 1, "name": "Bilateral treaty and agenda transitions", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "diplomacy-deep-treaty.json"
    path.write_text(json.dumps(build_suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
