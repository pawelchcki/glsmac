"""Generate ranked commerce matrices and independently adjustable trade fixtures."""

import json
from itertools import product
from pathlib import Path

from base_lifecycle.commerce_original import ALGORITHM


def faction(slot, *, rule=0, economy=0, owned=0, sanctions=0, alien=False):
    return dict(slot=slot, rule_commerce=rule, pending_economy=economy,
                owned_commerce_techs=owned, sanction_turns=sanctions, alien=alien)


def relation(peer=2, forward="treaty", reverse="treaty", victim=False):
    return dict(peer=peer, forward=forward, reverse=reverse, atrocity_victim=victim)


def generate():
    baseline = dict(bases=[[1, 21], [2, 35]], current_base=0,
                    factions=[faction(1), faction(2)], relations=[relation()],
                    governor=-1, trade_passes=0, trade_repeals=0, commerce_tech_count=3,
                    convoy_energy=0, empath_guild_base=-1, planetary_energy_grid_base=-1)
    cases = []
    seen = set()

    def add(label, **changes):
        data = dict(baseline, **changes)
        encoded = json.dumps(data, sort_keys=True)
        if encoded not in seen:
            cases.append(dict(id=label, algorithm=ALGORITHM, input=data))
            seen.add(encoded)

    add("baseline")
    statuses = ("none", "truce", "vendetta", "pact_bit_only", "treaty", "pact")
    for a, b, governor, votes in product(statuses, statuses, (-1, 1, 2), ((0, 0), (1, 0), (2, 2))):
        passes, repeals = votes
        add(f"diplo-{a}-{b}-gov{governor}-votes{passes}{repeals}", governor=governor,
            relations=[relation(forward=a, reverse=b)], trade_passes=passes, trade_repeals=repeals)

    for mask, a, b, alien, gov in product(range(2), (0, 1, 20), (0, 1), range(4), (-1, 1)):
        add(f"embargo-victim{mask}-sanctions{a}-{b}-alien{alien}-gov{gov}",
            factions=[faction(1, sanctions=a, alien=bool(alien & 1)),
                      faction(2, sanctions=b, alien=bool(alien & 2))],
            relations=[relation(forward="pact", reverse="pact", victim=bool(mask))], governor=gov)

    for rule, econ, count, owned in product((0, 1, 3), (-4, 0, 2, 3, 4, 5, 6), (0, 1, 3, 8),
                                            ("none", "one", "all")):
        acquired = {"none": 0, "one": min(1, count), "all": count}[owned]
        add(f"rating-rule{rule}-econ{econ}-available{count}-owned{acquired}",
            commerce_tech_count=count,
            factions=[faction(1, rule=rule, economy=econ, owned=acquired),
                      faction(2, rule=1, economy=3, owned=count - acquired)],
            relations=[relation(forward="pact", reverse="pact")])

    for total, gov, status in product((*range(0, 34), 63, 64, 65, 127, 128, 129, 2048, 4096),
                                      (-1, 1, 2), ("treaty", "pact")):
        add(f"round-sum{total}-{status}-gov{gov}", governor=gov,
            bases=[[1, total // 2], [2, total - total // 2]],
            relations=[relation(forward=status, reverse=status)])

    energies = ([25, 50, 25, 50, 25, 50], [9, 8, 7, 6, 5, 4],
                [0, 1, 2, 3, 4, 5], [8, 8, 9, 9, 8, 10])
    rosters = ([1, 2, 1, 2, 1, 2], [2, 1, 1, 2, 2, 1], [1, 1, 2, 1, 1, 2],
               [2, 2, 2, 2, 2, 1])
    for layout, pattern, current, convoy in product(range(4), range(4), range(6), (0, 32)):
        bases = [list(row) for row in zip(rosters[layout], energies[pattern], strict=True)]
        peer = 3 - bases[current][0]
        add(f"rank-layout{layout}-energy{pattern}-base{current}-convoy{convoy}", bases=bases,
            current_base=current, convoy_energy=convoy, relations=[relation(peer, "pact", "pact")])

    for guild, grid, governor in product((-1, 0, 1), (-1, 0, 1), (-1, 1, 2)):
        add(f"projects-guild{guild}-grid{grid}-gov{governor}",
            empath_guild_base=guild, planetary_energy_grid_base=grid, governor=governor)

    # Every active faction can be the source, last partner, tied partner or
    # participant whose treaty exists but whose roster contains no base.
    for owner, missing, current_round in product(range(1, 8), range(0, 8), range(2)):
        if missing == owner:
            continue
        peers = [slot for slot in range(1, 8) if slot != owner]
        slots = [slot for slot in range(1, 8) if slot != missing]
        bases = [[slot, 8 + (slot * 3) % 7] for slot in slots] + [
            [slot, 5 + slot % 3] for slot in reversed(slots) if slot == owner or slot % 2]
        current = [i for i, row in enumerate(bases) if row[0] == owner][current_round]
        add(f"roster-source{owner}-missing{missing}-round{current_round}", bases=bases, current_base=current,
            factions=[faction(slot, rule=slot % 3, owned=slot % 4) for slot in range(1, 8)],
            relations=[relation(slot, "pact" if slot % 2 else "treaty", "treaty") for slot in peers],
            governor=7, trade_passes=1)
    return dict(version=1, name="Ranked inter-faction commerce at a selected base", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "base-lifecycle-commerce.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
