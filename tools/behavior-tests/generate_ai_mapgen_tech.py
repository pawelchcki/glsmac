"""Generate deterministic synthetic technology valuation and seeded research choices."""

from itertools import product
import json
from pathlib import Path

from ai_mapgen.tech_original import ALGORITHM


def generate():
    cases = []

    def add(case_id, values):
        cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values})

    baseline = dict(mode="value", faction=1, priorities=[0, 0, 0, 0], blind=False,
                    tech=10, weights=[2, 4, 3, 5], human=False, owners=0, vendettas=0,
                    regional_bases=0, turn=1, tech_flags=0, psi_rule=0, population_rule=0)
    # Within each technology all sixteen profiles use exactly the same world.
    for tech in range(89):
        weights = [(tech + offset) % 8 + 1 for offset in (0, 3, 6, 1)]
        for profile in range(16):
            priorities = [(profile >> bit) & 1 for bit in range(4)]
            add(f"tech-{tech:02d}-priority-{profile:02d}",
                baseline | dict(tech=tech, weights=weights, priorities=priorities,
                                faction=1 + tech % 7))
    # Paired worlds quantify the human flag, ownership, diffusion and blind rules.
    for tech, owners, human, blind in product((0, 10, 47, 87, 88), (0, 2, 4, 6, 252, 254),
                                              (False, True), (False, True)):
        add(f"trade-{tech}-{owners}-{int(human)}-{int(blind)}",
            baseline | dict(tech=tech, owners=owners, human=human, blind=blind,
                            priorities=[0, 1, 0, 1]))
    for turn, flags, rivals, bases in product((1, 249, 250, 251, 400), (0, 1), (0, 4, 252),
                                              (0, 1, 3, 4, 8)):
        add(f"turn-{turn}-flags-{flags}-vendettas-{rivals}-bases-{bases}",
            baseline | dict(regional_bases=bases, turn=turn, tech_flags=flags, vendettas=rivals))
    for tech, psi, pop in product((0, 32, 63, 88), (-25, 0, 25), (-3, 0, 3)):
        add(f"tech-{tech}-psi-{psi}-population-{pop}",
            baseline | dict(tech=tech, psi_rule=psi, population_rule=pop))
    # The first and last slots, expansion gating, ownership and former precedence
    # are exercised with identical choice rows and multiple game RNG states.
    selection = dict(mode="select", faction=7, priorities=[1, 0, 0, 0])
    for seed, blind, expansion, former, mask in product(
            (0, 1, 0x12345678, 0xFFFFFFFF), (False, True), (False, True),
            (-1, 79), range(8)):
        choices = [{"id": tech, "weights": weights, "owned": bool(mask & (1 << slot))}
                   for slot, (tech, weights) in enumerate(((0, [0, 4, 2, 1]),
                                                          (79, [3, 1, 2, 0]),
                                                          (87, [1, 4, 0, 3])))]
        add(f"choose-{seed}-{int(blind)}-{int(expansion)}-{former}-{mask}",
            selection | dict(seed=seed, blind=blind, expansion=expansion,
                             former_tech=former, choices=choices))
    for slot, tech in product((1, 4, 7), (0, 1, 73, 78, 87, 88)):
        add(f"single-faction-{slot}-tech-{tech}",
            selection | dict(faction=slot, seed=13, blind=False, expansion=True, former_tech=-1,
                             choices=[{"id": tech, "weights": [0] * 4, "owned": False}]))
    # For computer slots, zero-valued available rows expose the original tie
    # ordering without entering the OS-backed per-thread CRT random generator.
    for slot, mask, blind, expansion in product((1, 4, 7), range(16), (False, True), (False, True)):
        choices = [{"id": tech, "weights": [0] * 4, "owned": bool(mask & (1 << bit))}
                   for bit, tech in enumerate((0, 10, 79, 87))]
        add(f"computer-{slot}-{mask}-{int(blind)}-{int(expansion)}",
            dict(mode="select-computer", faction=slot, priorities=[0] * 4, seed=13, blind=blind,
                 expansion=expansion, former_tech=-1, choices=choices))
    return {"version": 1, "name": "Technology priority valuation and seeded research selection",
            "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "ai-mapgen-tech.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
