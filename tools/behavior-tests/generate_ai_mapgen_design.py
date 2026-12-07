"""Generate controlled competition between component rows in the original design selectors."""

from itertools import product
import json
from pathlib import Path

from ai_mapgen.design_original import WEAPON, ARMOR, CHASSIS, REACTOR


def generate():
    cases = []
    seen = set()

    def add(algorithm, name, rows, known=(), faction=3, **query):
        data = dict(faction=faction, components=rows, known_techs=list(known), **query)
        key = (algorithm, json.dumps(data, sort_keys=True))
        if key not in seen:
            cases.append(dict(id=name, algorithm=algorithm, input=data))
            seen.add(key)

    # Availability subsets for four reactors, including the final ownership-table boundary.
    for requirements, mask, faction in product(
        ((0, 1, 86, 87), (-1, 1, 86, 88), (-2, 1, 86, 87)), range(16), (1, 4, 7)
    ):
        rows = [dict(slot=i, tech=t) for i, t in enumerate(requirements)]
        known = [t for i, t in enumerate(requirements) if t >= 0 and mask & (1 << i)]
        add(REACTOR, f"reactor-pr{requirements[0]}-end{requirements[3]}-mask{mask}-f{faction}",
            rows, known, faction)

    def weapon(slot, offense, mode, cost, tech=-1):
        return dict(slot=slot, offense=offense, mode=mode, cost=cost, tech=tech)

    for slot, gate, budget, restrict in product((1, 8, 22, 23, 24, 25), (-2, -1, 87, 88),
                                                (4, 5, 6), (False, True)):
        rows = [weapon(0, 1, 0, 0), weapon(slot, 7, 2, 5, gate)]
        add(WEAPON, f"weapon-elig-{slot}-tech{gate}-b{budget}-r{int(restrict)}", rows, [87, 88],
            budget=budget, restrict_modes=restrict)
    for mode, attack, restrict, budget in product(
        (0, 1, 2, 3, 8, 16), (-1, 0, 1, 5, 98, 99, 127), (False, True), (5, -1, -2, -3, -8, -16)
    ):
        rows = [weapon(1, 5, 0, 5), weapon(12, attack, mode, 5), weapon(15, 5, mode, 5, 3)]
        add(WEAPON, f"weapon-mode{mode}-atk{attack}-r{int(restrict)}-b{budget}", rows, [3],
            budget=budget, restrict_modes=restrict)

    for slot, defense, expansion, budget, owned in product(
        (1, 9, 10, 13), (-1, 0, 1, 2, 6, 127), (False, True), (4, 5, 255), (False, True)
    ):
        rows = [dict(slot=0, defense=2, cost=0, tech=-1),
                dict(slot=slot, defense=defense, cost=5, tech=87)]
        add(ARMOR, f"armor-{slot}-def{defense}-x{int(expansion)}-b{budget}-k{int(owned)}",
            rows, [87] if owned else [], budget=budget, expansion=expansion)

    def chassis(slot, triad, speed, reach=0, missile=False, tech=-1):
        return dict(slot=slot, triad=triad, speed=speed, range=reach, missile=missile, tech=tech)

    for triad, request, speed, missile, reach, owned in product(
        (-1, 0, 1, 2), (-2, -1, 0, 3, 4, 5, 255), (3, 4, 5), (False, True), (0, 1), (False, True)
    ):
        rows = [chassis(1, 0, 3), chassis(3, 1, 4), chassis(4, 2, 4, 2),
                chassis(8, 2, speed, reach, missile, 0)]
        name = f"chassis-t{triad}-q{request}-s{speed}-m{int(missile)}-r{reach}-k{int(owned)}"
        add(CHASSIS, name, rows, [0] if owned else [], triad=triad, speed_request=request)
    for algorithm, options in ((WEAPON, dict(budget=0, restrict_modes=False)),
                               (ARMOR, dict(budget=0, expansion=True)),
                               (CHASSIS, dict(triad=-1, speed_request=0)), (REACTOR, {})):
        add(algorithm, algorithm.split(".")[1] + "-empty", [], **options)
    return dict(version=1, name="AI prototype design component selectors", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "ai-mapgen-design.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
