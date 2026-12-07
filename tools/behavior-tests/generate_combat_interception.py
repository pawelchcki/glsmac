#!/usr/bin/env python3
"""Generate stationed-vehicle dispatch inputs on a synthetic 16 by 8 map."""

from itertools import product
import json
from pathlib import Path

from combat.combat_interception_original import ALGORITHM, HEIGHT, TRIADS, WIDTH


def stationed(pos, **changes):
    return dict(position=list(pos), site="base", owner=1, triad="air", air_superiority=True, carrier_deck=False,
                offense=4, reactor=1, damage=0, state=0x304, order=2) | changes


def suite():
    cases = []
    seen = set()

    def add(case_id, flat, target, units):
        values = dict(flat=flat, target=list(target), units=units)
        key = json.dumps(values, sort_keys=True)
        if key not in seen:
            cases.append(dict(id=case_id, algorithm=ALGORITHM, input=values))
            seen.add(key)

    for flat, site, x in product((False, True), ("base", "airbase"), (0, 8)):
        origin = (x, 4)
        for y in range(HEIGHT):
            for tx in range(y % 2, WIDTH, 2):
                add(f"reach-{int(flat)}-{site}-{x}-{tx}-{y}", flat, (tx, y),
                    [stationed(origin, site=site)])

    for triad, superior, owner in product(TRIADS, (False, True), (1, 2)):
        add(f"gate-{triad}-{int(superior)}-{owner}", True, (6, 4),
            [stationed((4, 4), triad=triad, air_superiority=superior, owner=owner)])

    # Compare both slot orders over weapons, reactor levels and near-loss damage.
    profiles = [(offense, reactor, damage) for offense in (1, 2, 4, 16) for reactor in (1, 2, 4)
                for damage in (0, 1, 10 * reactor - 1)]
    for i, (offense, reactor, damage) in enumerate(profiles):
        for j, (peer_offense, peer_reactor, peer_damage) in enumerate(profiles[::3]):
            add(f"choice-{i:02d}-{j:02d}", False, (8, 4), [
                stationed((6, 4), offense=offense, reactor=reactor, damage=damage),
                stationed((10, 4), site="airbase", offense=peer_offense, reactor=peer_reactor,
                          damage=peer_damage, order=1, state=0x03004004),
            ])

    for target, second, strength, order, state in product(
            ((6, 4), (8, 4), (0, 0)), ((4, 4), (6, 4)), (1, 4, 16),
            (0, 1, 2), (0, 0x204, 0x03004304)):
        add(f"stack-{target[0]}-{second[0]}-{strength}-{order}-{state:x}", True, target, [
            stationed((4, 4)), stationed(second, offense=strength, order=order, state=state)])
    for carrier, aboard, flat, reverse in product((False, True), repeat=4):
        ship = stationed((0, 4), site="open_ocean", triad="sea", carrier_deck=carrier, air_superiority=False)
        aircraft = stationed((0, 4) if aboard else (2, 4), site="open_ocean")
        for tx in (0, 2, 4, 6, 12, 14):
            units = [aircraft, ship] if reverse else [ship, aircraft]
            add(f"carrier-{int(carrier)}-{int(aboard)}-{int(flat)}-{int(reverse)}-{tx}",
                flat, (tx, 4), units)
    add("empty-roster", True, (8, 4), [])
    return dict(version=1, name="Nonlocal interceptor dispatch", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "combat-interception.json"
    document = suite()
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(document['cases'])} synthetic dispatch cases")
