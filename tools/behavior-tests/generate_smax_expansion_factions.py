#!/usr/bin/env python3
"""Build original-executable cases for faction-granted abilities and garrison psych."""

from itertools import permutations, product
import json
from pathlib import Path

from smax_expansion.factions_original import ALGORITHM, GATES


def technology_cases():
    def case(name, values):
        return {"id": name, "algorithm": ALGORITHM, "input": values}

    share = dict(operation="tech_share", source=1, recipient=6, tech=80, owners=30, threshold=3,
                 pacts=0, infiltrated=0, aliens=0, techshare=True, expansion=True,
                 governor=-1, guild_owner=-1)
    # Independent directed relationships and human/alien owners with the same tech.
    for pacts, infiltrated, threshold in product((0, 2, 6, 14), (0, 2, 8, 24),
                                                 range(1, 6)):
        yield case(f"tech-share-contact-{pacts}-{infiltrated}-{threshold}",
                   share | dict(pacts=pacts, infiltrated=infiltrated, threshold=threshold))
    for owners, aliens, governor, guild in product((2, 6, 14, 30, 190, 254), (0, 2, 12, 254),
                                                   (-1, 2, 6), (-1, 3, 6)):
        yield case(f"tech-share-offices-{owners}-{aliens}-{governor}-{guild}",
                   share | dict(owners=owners, aliens=aliens, governor=governor, guild_owner=guild,
                                tech=87))
    for threshold, gated, expansion in product(range(8), (False, True), (False, True)):
        yield case(f"tech-share-rules-{threshold}-{int(gated)}-{int(expansion)}",
                   share | dict(threshold=threshold, expansion=expansion, techshare=gated, tech=0))
    for source, recipient in permutations(range(1, 8), 2):
        owners = 254 ^ (1 << recipient)
        yield case(f"tech-share-slots-{source}-{recipient}", share | dict(
            source=source, recipient=recipient, owners=owners, governor=recipient, threshold=6, tech=1))

    capture = dict(operation="tech_conquest", captor=1, victim=7, population=3, tech_ranking=4,
                   research=17, victim_techs=15, captor_techs=0, spoils=False, techsteal=False)
    for (captor, victim), spoils, steal in product(permutations(range(1, 8), 2),
                                                   (False, True), (False, True)):
        yield case(f"tech-conquest-slots-{captor}-{victim}-{int(spoils)}-{int(steal)}",
                   capture | dict(captor=captor, victim=victim, spoils=spoils, techsteal=steal))
    for captor_techs, victim_techs in product(range(16), repeat=2):
        yield case(f"tech-conquest-inventory-{captor_techs}-{victim_techs}",
                   capture | dict(captor_techs=captor_techs, victim_techs=victim_techs, population=2))
    for size, ranking in product((1, 2, 3, 7, 8, 15, 16, 64), (0, 1, 2, 3, 4, 5, 6, 7, 180)):
        yield case(f"tech-conquest-credit-{size}-{ranking}",
                   capture | dict(population=size, tech_ranking=ranking, victim_techs=7,
                                  captor_techs=2, research=0))


def suite():
    cases = []

    def add(name, values):
        cases.append({"id": name, "algorithm": ALGORITHM, "input": values})

    def ability(name, **changes):
        data = dict(operation="ability", design=128, weapon=0, alien=False, installed=[],
                    query=[26], free_rules=[], nethack_owner=-1)
        add(name, data | changes)

    def psych(name, **changes):
        data = dict(operation="psych", faction=5, population=12, nodrone=0, wormpolice=False,
                    brood_pit=False, difficulty=5, police=0, psych=0, garrison=[])
        add(name, data | changes)

    for slot, gate, installed in product(range(29), GATES, (False, True)):
        ability(f"free-{slot}-{gate}-installed-{int(installed)}", query=[slot],
                installed=[slot] if installed else [], free_rules=[{"slot": slot, "gate": gate}])
    for owner, offset, gate in product(range(8), (0, 63), ("always", "known", "rival", "disabled")):
        ability(f"marine-design-{owner}-{offset}-{gate}", design=64 * owner + offset,
                weapon=13, free_rules=[{"slot": 26, "gate": gate}])
    for position, gate in product(range(8), GATES):
        rules = [None] * 8
        rules[position] = {"slot": 26, "gate": gate}
        ability(f"marine-rule-index-{position}-{gate}", free_rules=rules)
    for first, last, query in product(("known", "rival"), ("known", "rival"), (1, 26, 28)):
        rules = [{"slot": 1, "gate": first}, None, {"slot": 26, "gate": last}]
        for label, sequence in (("forward", rules), ("reverse", rules[::-1])):
            ability(f"rule-order-{label}-{first}-{last}-query-{query}", query=[query],
                    free_rules=sequence)
    for owner, host, weapon, multi in product(range(1, 8), (-1, 0, 1, 2, 3, 4, 5, 6, 7),
                                              (20, 21, 22), (False, True)):
        ability(f"nethack-{owner}-host-{host}-weapon-{weapon}-multi-{int(multi)}",
                design=owner * 64, nethack_owner=host, weapon=weapon, query=[26, 28] if multi else [28])
    for owner, alien, query in product(range(8), (False, True), ((), (1,), (1, 26), (26,))):
        ability(f"radar-{owner}-alien-{int(alien)}-query-" + (".".join(map(str, query)) or "empty"),
                design=owner * 64 + 63, alien=alien, query=list(query))

    for pop, difficulty, no_drone in product((1, 2, 3, 4, 5, 6, 8, 12, 16, 24, 32),
                                             range(6), (0, 1, 2, 4)):
        psych(f"free-drones-pop-{pop}-difficulty-{difficulty}-nodrone-{no_drone}",
              faction=3, population=pop, difficulty=difficulty, nodrone=no_drone)
    for garrison, police, enabled, pit in product(
            (("scout",), ("mind_worms",), ("spore_launcher",), ("locusts",), ("isle",),
             ("sea_psi_defender",), ("air_psi_defender",), ("police_infantry",), ("scout", "mind_worms"), ("mind_worms", "scout"),
             ("mind_worms",) * 3, ("isle", "spore_launcher", "police_infantry")),
            (-5, -2, -1, 0, 1, 2, 3, 5), (False, True), (False, True)):
        name = f"cult-{'.'.join(garrison)}-police-{police}-worm-{int(enabled)}-pit-{int(pit)}"
        psych(name, garrison=list(garrison), police=police, wormpolice=enabled, brood_pit=pit)
    for points, faction, with_rules in product((0, 1, 2, 3, 4, 8, 16, 32), range(1, 8), (False, True)):
        psych(f"combined-psych-{points}-slot-{faction}-rules-{int(with_rules)}",
              faction=faction, wormpolice=with_rules, nodrone=int(with_rules), brood_pit=True,
              garrison=["scout", "spore_launcher"], psych=points)
    cases.extend(technology_cases())
    return {"version": 1, "name": "SMAX faction rule effects", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "cases/smax-expansion-factions.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
