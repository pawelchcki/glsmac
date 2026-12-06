"""Generate bounded candidate-site and former-order fixtures."""

from itertools import product
import json
from pathlib import Path

from ai_strategy import upgrade
from ai_strategy.colony_original import BONUS, FORMER, SITE, TERRAIN


def upgrade_cases():
    cases = []
    seen = set()

    def add(name, **changes):
        d = dict(faction=1, credits=100, human_credits=100, human_rank=3, difficulty=3,
                 count=1, rows=2, power=0, tech=0, morale=3, defender=False,
                 prototyped=True, source_trained=False, target_trained=False,
                 nano_factory=False, source_predefined=False) | changes
        key = tuple(d.values())
        if key not in seen:
            cases.append(dict(id="upgrade-" + name, algorithm=upgrade.ALGORITHM, input=d))
            seen.add(key)

    for credits, count, rows in product((0, 1, 9, 10, 79, 80, 81, 151, 152, 153, 159, 160, 161,
                                        399, 400, 401, 999, 1000, 1999, 2000), (0, 1, 2, 4), (0, 1, 2, 5)):
        add(f"budget-{credits}-count{count}-rows{rows}", credits=credits, count=count, rows=rows)
    for rank, difficulty, power, tech, defense in product((0, 3, 6, 7), (0, 3, 5), (0, 1),
                                                         (0, 1), (False, True)):
        add(f"rank{rank}-d{difficulty}-power{power}-tech{tech}-def{int(defense)}",
            human_rank=rank, difficulty=difficulty, power=power, tech=tech, defender=defense,
            credits=100, rows=3)
    for predef, built, nano, src, dest, morale in product((False, True), (False, True), (False, True),
                                                          (False, True), (False, True), (0, 3, 6)):
        add(f"state-p{int(predef)}-b{int(built)}-n{int(nano)}-s{int(src)}-t{int(dest)}-m{morale}",
            credits=2500, rows=3, source_predefined=predef, prototyped=built, nano_factory=nano,
            source_trained=src, target_trained=dest, morale=morale, tech=1, power=1, faction=7)
    return cases


def generate():
    cases = []
    def add(key, algorithm, **inputs):
        cases.append(dict(id=key, algorithm=algorithm, input=inputs))

    for center, ring, n, water in product(
            ("arid", "moist", "rolling", "shelf", "ocean", "rocky", "fungus", "monolith"),
            ("rainy", "shelf", "mine", "fungus", "forest", "river", "monolith"),
            range(6), (False, True)):
        x, y = ((12, 8), (0, 0), (23, 15), (0, 8), (23, 7), (12, 8))[n]
        add(f"site-{center}-{ring}-{n}-{int(water)}", SITE, x=x, y=y, terrain=center,
            ring=ring, background=("moist", "forest", "shelf", "arid", "rolling", "fungus")[n],
            bases=("none", "near", "outer", "two", "far", "near")[n],
            seed=(0, 1, 37, 65535, 101, 0)[n], turn=(1, 149, 150, 151, 199, 300)[n],
            wrapped=n in (1, 3, 5), water_mode=water, bonus=tuple(BONUS)[n % 4], ring_bonus="none")
    for n, bases, turn, location in product(range(4), ("none", "near", "outer", "two", "far"),
                                            (149, 150, 151), ("interior", "seam", "wrapped")):
        add(f"site-spacing-{n}-{bases}-{turn}-{location}", SITE,
            x=22 if location != "interior" else 12, y=8,
            terrain="moist", ring=("rainy", "sea_fungus", "fungus", "forest")[n],
            background="river", bases=bases, seed=121, turn=turn, wrapped=location == "wrapped",
            water_mode=False, bonus="none", ring_bonus="none")

    for center, ring, bonus in product(("moist", "rolling", "shelf"), ("river", "monolith", "shelf"), BONUS):
        add(f"site-deposits-{center}-{ring}-{bonus}", SITE, x=10, y=8, terrain=center,
            ring=ring, background="rainy", bases="none", seed=1, turn=1, wrapped=False,
            water_mode=center == "shelf", bonus="none", ring_bonus=bonus)
    for count, other, surplus in product(range(5), range(5), (1, 2)):
        if count + other > 4:
            continue
        add(f"former-sea-balance-{count}-{other}-{surplus}", FORMER, terrain="kelp",
            known_mask=255, faction=3, turn=80, base_flags=0, surplus=surplus,
            base_context=True, fungus_food=0, land_option=False, bonus="none",
            nearby_sea=["platform"] * count + ["tidal"] * other)
    for i, mask, ctx, flag in product(range(len(TERRAIN)), (0, 1, 4, 8, 16, 32, 63, 128, 255),
                                      (False, True), (False, True)):
        key = tuple(TERRAIN)[i]
        add(f"former-{key}-{mask}-{int(ctx)}-{int(flag)}", FORMER, terrain=key,
            known_mask=mask, faction=1 + i % 7, turn=50, base_flags=i % 8, surplus=i % 5 - 2,
            base_context=ctx, fungus_food=i % 5, land_option=flag, bonus="none", nearby_sea=[])
    for i, b, flags, turn in product(range(6), tuple(BONUS), (0, 1, 2, 4), (49, 50, 51)):
        add(f"former-base-{i}-{b}-{flags}-{turn}", FORMER,
            terrain=("shelf", "kelp", "arid", "rolling", "rocky", "farm")[i], known_mask=255,
            faction=1, turn=turn, base_flags=flags, surplus=(-2, 1, 2, 3, 0, 4)[i],
            base_context=True, fungus_food=0, land_option=True, bonus=b, nearby_sea=["platform", "platform", "tidal", "tidal"][:i % 5])
    for t, mask in product(("rolling", "kelp"), range(256)):
        add(f"former-unlocks-{t}-{mask}", FORMER, terrain=t, known_mask=mask, faction=7,
            turn=10, base_flags=0, surplus=2, base_context=True, fungus_food=0,
            land_option=False, bonus="energy", nearby_sea=[])
    cases.extend(upgrade_cases())
    return dict(version=1, name="Original colony-site, terraforming and fleet upgrade decisions", cases=cases)


if __name__ == "__main__":
    out = Path(__file__).parent / "cases/ai-strategy-colony.json"
    out.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n")
