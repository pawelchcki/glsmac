"""Generate named stack-selection matrices from synthetic vehicle profiles."""

import itertools
import json
from pathlib import Path

from combat_tactical.defender_original import ALGORITHM


def unit(profile, morale=2, damage=0, designated=False):
    return dict(profile=profile, morale=morale, damage=damage, designated=designated)


def suite():
    cases = []
    inputs = set()

    def add(family, attacker, defenders, *, site="land", chain=None, start=1, prefer=False):
        values = dict(attacker=unit(attacker), stack=defenders, site=site, start=start,
                      chain=list(chain or range(1, len(defenders) + 1)), prefer_artillery=prefer)
        key = json.dumps(values, sort_keys=True)
        if key not in inputs:
            cases.append(dict(id=f"{family}-{len(cases):04}", algorithm=ALGORITHM, input=values))
            inputs.add(key)

    # All starts and link permutations, equal units and independently set designations.
    for n in (1, 2, 3):
        for chain, start, marked in itertools.product(itertools.permutations(range(1, n + 1)),
                                                       range(1, n + 1), range(n + 1)):
            add("ties", "line", [unit("garrison", designated=i == marked) for i in range(1, n+1)],
                chain=chain, start=start)

    # Every integer damage level of the highlighted fission or fusion defender
    # at five opponent health states, keeping unit strengths otherwise fixed.
    for first, max_damage in (("garrison", 9), ("fusion", 19)):
        for damage, rival_damage in itertools.product(range(max_damage + 1), (0, 1, 4, 8, 9)):
            add("damage", "line", [unit(first, damage=damage), unit("garrison", damage=rival_damage)])

    for attacker, pair, first, second in itertools.product(
            ("line", "psi"), (("garrison", "trance"), ("psi_armor", "line"), ("aaa", "jammer")),
            range(7), range(7)):
        add("morale", attacker, [unit(pair[0], morale=first), unit(pair[1], morale=second)])

    # Mixed triads, land units on sea tiles, open-air/sheltered aircraft,
    # artillery preference, and a carrier flag independent of aircraft SAM.
    for site, rows in (
        ("land", [("garrison", "jet"), ("aaa", "fighter"), ("garrison", "artillery")]),
        ("land_base", [("foil", "garrison"), ("jet", "fighter"), ("psi_armor", "artillery")]),
        ("airbase", [("jet", "garrison"), ("trance", "fighter")]),
        ("bunker", [("jammer", "artillery"), ("trance", "garrison")]),
        ("ocean", [("foil", "garrison"), ("carrier", "jet"), ("foil", "fighter")]),
        ("sea_base", [("foil", "garrison"), ("carrier", "fighter"), ("aaa", "artillery")]),
    ):
        for (one, two), attacker, prefer, marked in itertools.product(
                rows, ("line", "rover", "psi", "jet", "fighter", "foil", "artillery"),
                (False, True), (0, 1, 2)):
            add("mixed", attacker, [unit(one, designated=marked == 1), unit(two, designated=marked == 2)],
                site=site, prefer=prefer, chain=[2, 1], start=1)

    for attacker, site, group, marked, chain in itertools.product(
            ("jet", "fighter", "foil"), ("ocean", "sea_base"),
            (("carrier", "fighter", "jet"), ("foil", "garrison", "fighter")),
            range(4), ((3, 1, 2), (2, 3, 1))):
        add("three_triad", attacker, [unit(p, damage=i, designated=marked == i)
                                      for i, p in enumerate(group, start=1)], site=site,
            chain=chain, start=3)

    for attacker, pair, site, start in itertools.product(
            ("probe", "line", "empath"), (("probe", "scout"), ("line", "psi"),
                                         ("scout", "artillery"), ("trance", "psi_armor")),
            ("land", "land_base"), (1, 2)):
        add("roles", attacker, [unit(pair[0]), unit(pair[1])], site=site, start=start)

    return dict(version=1, name="Tactical stack defender selection", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "cases/combat-tactical-defender.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
