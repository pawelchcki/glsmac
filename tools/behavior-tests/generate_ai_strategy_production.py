"""Generate boundary and interaction matrices for original production helpers."""

from itertools import product
import json
from pathlib import Path

from ai_strategy.production_original import BUILD, CLAIM, MAKING, MAINT, PRIORITIES, WANTS


def generate():
    cases = []

    def add(algorithm, name, **data):
        cases.append({"id": name, "algorithm": algorithm, "input": data})

    for population, plan, terrain, garrison, food, former in product(
        (1, 3, 7), (0, 2, 7), ("arid", "farm", "forest", "mine", "rocky"),
        (False, True), (2, 4), (False, True),
    ):
        add(BUILD, f"build-p{population}-r{plan}-{terrain}-g{int(garrison)}-f{food}-u{int(former)}",
            population=population, region_plan=plan, terrain=terrain, garrison=garrison,
            food_per_citizen=food, former_available=former)

    for item, active_mask, matching, score in product(
        (0, 511, -8, -69, -70, -106), range(16), ((0,), (1,), (2,), (3,), (0, 3)),
        (-1, 0, 1),
    ):
        priorities = {
            name: dict(active=bool(active_mask & (1 << index)),
                       item=item if index in matching else 12, score=0)
            for index, name in enumerate(PRIORITIES)
        }
        slots = "".join(str(i) for i in matching)
        add(CLAIM, f"claim-i{item}-active{active_mask}-slots{slots}-s{score}",
            item=item, score=score, priorities=priorities)
    for score in (-2**31, -2**31 + 1, -3, -2, -1, 0, 1, 2**31 - 2, 2**31 - 1):
        for active_mask in (0, 1, 3, 7, 15):
            priorities = {
                name: dict(active=bool(active_mask & (1 << index)), item=-71, score=threshold)
                for index, (name, threshold) in
                enumerate(zip(PRIORITIES, (-2**31, -2, 1, 2**31 - 1)))
            }
            add(CLAIM, f"claim-shared-s{score}-active{active_mask}", item=-71,
                score=score, priorities=priorities)

    for strictness, item, queued, installed in product(
        range(4), (-106, -71, -70, -69, -65, -64, -10, -1, 0, 63, 511),
        (-70, -65, -64, -10, -1, 63), ([], [10], [1, 64], [1, 10, 64]),
    ):
        tag = ".".join(map(str, installed)) or "none"
        add(MAKING, f"retool-s{strictness}-i{item}-q{queued}-built-{tag}",
            base=(abs(queued) % 8), item=item, queued=queued,
            strictness=strictness, installed=installed)

    # Always include the requested facility's actual prerequisite with both early and late
    # matching grants. Unrelated grants point at a different synthetic facility.
    def grant(kind, facility):
        return {"kind": kind, "facility": facility}

    for facility, fee, prerequisite, known, profile in product(
        (1, 8, 24, 41), (0, 1, 7), (-2, -1, 0, 87, 88), (False, True),
        ("none", "facility", "freefac", "unrelated", "last", "miss"),
    ):
        # For sentinel prerequisites the owned/unowned toggle would repeat the same input.
        if prerequisite < 0 and known:
            continue
        other = 1 if facility != 1 else 2
        profiles = {
            "none": [], "facility": [grant(2, facility)], "freefac": [grant(12, facility)],
            "unrelated": [grant(3, facility)], "last": [grant(12, other)] * 7 + [grant(12, facility)],
            "miss": [grant(2, other), grant(12, other)],
        }
        add(MAINT, f"maint-f{facility}-fee{fee}-t{prerequisite}-k{int(known)}-{profile}",
            faction=1 + facility % 7, facility=facility, nominal_fee=fee, prerequisite=prerequisite,
            bonuses=profiles[profile], difficulty=3, known_techs=[prerequisite] if known else [])

    for faction, difficulty, mask, granted in product((1, 4, 7), range(6), range(8), (False, True)):
        add(MAINT, f"command-f{faction}-d{difficulty}-tech{mask}-grant{int(granted)}",
            faction=faction, facility=27, nominal_fee=11, prerequisite=-1,
            bonuses=[{"kind": 2, "facility": 27}] if granted else [], difficulty=difficulty,
            known_techs=[tech for tech in (0, 1, 2) if mask & (1 << tech)])

    design = dict(flags=5, plan=2, triad=0, speed=3, mode=1, offense=3, armor=1)
    peer = dict(design, slot=63)

    def prototypes(name, target, others, defenses=(0, 2, 1, 3, -1), faction=7):
        add(WANTS, name, faction=faction, design_slot=63 if faction == 7 else 0,
            design=target, alternatives=others, armor_defenses=list(defenses))

    for flags, other_flags, slot in product((0, 1, 4, 5, 7), (0, 1, 4, 5, 7), (0, 17, 63)):
        prototypes(f"proto-flags-{flags}-{other_flags}-slot{slot}", dict(design, flags=flags),
                   [dict(peer, flags=other_flags, slot=slot)], faction=1)
    for ours, theirs, offense, strength in product((0, 2, 3, 9), (0, 2, 3, 9),
                                                  (-1, 0, 3), (-1, 0, 2, 3, 4)):
        prototypes(f"proto-weapon-m{ours}-{theirs}-a{offense}-{strength}",
                   dict(design, mode=ours, offense=offense),
                   [dict(peer, mode=theirs, offense=strength)])
    for own_plan, peer_plan, triad, other_triad, speed in product(
        (0, 2, 8, 14), (0, 2, 8, 14), range(3), range(3), (2, 3, 4)
    ):
        prototypes(f"proto-mobility-p{own_plan}-{peer_plan}-t{triad}-{other_triad}-s{speed}",
                   dict(design, plan=own_plan, triad=triad),
                   [dict(peer, plan=peer_plan, triad=other_triad, speed=speed)], faction=4)
    for ours, theirs, speed in product(range(6), range(6), (2, 3, 4)):
        prototypes(f"proto-armor-{ours}-{theirs}-s{speed}", dict(design, armor=ours),
                   [dict(peer, armor=theirs, speed=speed)], defenses=(0, 2, 1, 3, -1, -1))
    for faction, slot in product(range(1, 8), (0, 31, 63)):
        slots = [slot, (slot + 1) % 64, (slot + 2) % 64]
        for eligible in (False, True):
            alternatives = [dict(peer, slot=slots[0], offense=2),
                            dict(peer, slot=slots[1], speed=2),
                            dict(peer, slot=slots[2], flags=5 if eligible else 1)]
            prototypes(f"proto-group-f{faction}-slot{slot}-eligible{int(eligible)}",
                       design, alternatives, faction=faction)
    prototypes("proto-empty", design, [])
    return {"version": 1, "name": "Original base production and prototype decision helpers",
            "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "ai-strategy-production.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
