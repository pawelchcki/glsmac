#!/usr/bin/env python3
"""Generate isolated unit quote, base menu and theft candidate fixtures."""

from itertools import product
import json
from pathlib import Path

from diplomacy_deep.probe_original import ALGORITHM


FIELD = dict(mode="field", actor=1, target=7, target_credits=0, actor_credits=400,
             target_probe=0, hq=None, flat_map=False, punishment_sphere=False, net_hack=False, hunter_seeker=False,
             immune=False, encrypted=False, air_superiority=False, enhanced=False, stacked=False,
             prototype_cost=1, target_kind="ordinary", plan="combat", cost_percent=100)
MENU = dict(mode="base_menu", actor=1, target=7, headquarters=False, infiltrated=False,
            steal_enabled=True, expansion=True, captive_slot=-1, technologies=[])
SCAN = dict(mode="theft_scan", actor=1, target=7, rng_seed=1, technologies=[])


def tech(slot, owners, *, gene=False, prereqs=(-1, -1)):
    return dict(id=slot, owners=owners, prerequisites=list(prereqs), gene_warfare=gene)


def build_suite():
    cases = []
    used = set()

    def add(label, template, **values):
        fixture = template | values
        key = json.dumps(fixture, sort_keys=True)
        if key not in used:
            used.add(key)
            cases.append(dict(id=label, algorithm=ALGORITHM, input=fixture))

    for rating, prototype_cost, plan, encrypted, percent in product(
        (-6, -2, -1, 0, 1, 2, 3, 4, 9), (1, 3, 17), ("combat", "colony", "terraform"),
        (False, True), (33, 100),
    ):
        add(f"price-p{rating}-c{prototype_cost}-{plan}-e{int(encrypted)}-b{percent}", FIELD,
            target_probe=rating, prototype_cost=prototype_cost, encrypted=encrypted, plan=plan,
            cost_percent=percent)

    for index, hq in enumerate((None, [6, 2], [12, 4], [35, 3], [36, 2], [38, 2], [62, 2])):
        for flat, sphere, project, credits in product((False, True), (False, True), (False, True),
                                                    (0, 11, 12, 13, 4095)):
            add(f"distance-{index}-{int(flat)}-{int(sphere)}-{int(project)}-{credits}", FIELD,
                hq=hq, flat_map=flat, punishment_sphere=sphere, net_hack=project,
                target_credits=credits)

    for shape, air, stack, immune, enhancement in product(
        ("ordinary", "air", "native_weapon", "spore_launcher"), (False, True), (False, True),
        (False, True), (False, True),
    ):
        add(f"target-{shape}-{int(air)}-{int(stack)}-{int(immune)}-{int(enhancement)}", FIELD,
            target_kind=shape, air_superiority=air, stacked=stack, immune=immune,
            enhanced=enhancement, target_probe=3)

    for kind, air, hunter, enhanced, rating in product(
        ("ordinary", "air"), (False, True), (False, True), (False, True), (0, 2, 3),
    ):
        add(f"defenses-{kind}-{int(air)}-{int(hunter)}-{int(enhanced)}-{rating}", FIELD,
            target_kind=kind, air_superiority=air, hunter_seeker=hunter, enhanced=enhanced,
            target_probe=rating)

    for treasury, percent in product((0, 1, 13, 14, 15, 27, 28, 29, 55, 56, 57, 58, 200),
                                     (0, 50, 100, 200)):
        add(f"funds-{treasury}-percent-{percent}", FIELD, actor_credits=treasury,
            cost_percent=percent)

    for hq, infil, enabled, expansion, captive, gene in product(
        (False, True), (False, True), (False, True), (False, True), (-1, 0, 6),
        ("absent", "target", "actor", "disabled", "first", "last"),
    ):
        rows = {"absent": [], "target": [tech(45, 128, gene=True)],
                "actor": [tech(45, 2, gene=True)], "disabled": [tech(45, 2, gene=True, prereqs=(-2, -1))],
                "first": [tech(0, 2, gene=True)], "last": [tech(88, 2, gene=True)]}[gene]
        add(f"actions-{int(hq)}-{int(infil)}-{int(enabled)}-{int(expansion)}-{captive}-{gene}",
            MENU, headquarters=hq, infiltrated=infil, steal_enabled=enabled, expansion=expansion,
            captive_slot=captive, technologies=rows)

    for seed, slot, owner, prereqs in product((0, 1, 2, 17, 981, 0xFFFFFFFF), (0, 41, 87, 88),
                                             (0, 2, 128, 130), ((-1, -1), (-2, -1))):
        add(f"theft-{seed}-{slot}-{owner}-{prereqs[0]}", SCAN, rng_seed=seed,
            technologies=[tech(slot, owner, prereqs=prereqs)])

    for seed in range(89):
        add(f"mixed-selection-{seed}", SCAN, rng_seed=seed,
            technologies=[tech(i, 130 if i % 4 == 0 else 128) for i in (0, 1, 13, 25, 44, 66, 87, 88)])
    for actor, target in product(range(1, 8), repeat=2):
        if actor != target:
            add(f"field-factions-{actor}-{target}", FIELD, actor=actor, target=target,
                encrypted=True, net_hack=True, cost_percent=75, target_credits=33)
            add(f"theft-factions-{actor}-{target}", SCAN, actor=actor, target=target,
                technologies=[tech(1, 1 << actor), tech(33, 1 << target),
                              tech(4, (1 << actor) | (1 << target))])

    return {"version": 1, "name": "Probe unit subversion, base action menus and tech theft scan", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "diplomacy-deep-probe.json"
    path.write_text(json.dumps(build_suite(), indent=2) + "\n", encoding="utf-8")
