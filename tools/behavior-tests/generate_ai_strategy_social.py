"""Generate social-policy recommendation and valuation matrices."""
from itertools import product
import json
from pathlib import Path

from ai_strategy.social_original import ALGORITHM


def generate():
    cases = []
    seen = set()
    default = dict(slot=3, priorities=[0, 0, 0, 0], fight=0, agenda=0, opposition=0,
                   current=[0] * 4, known_tech_mask=0x249, population=[3, 5],
                   relation="truce", rival_mind_control_total=0, focus_rating=0)

    def add(name, **changes):
        data = {**default, **changes}
        signature = json.dumps(data, sort_keys=True)
        if signature not in seen:
            cases.append(dict(id=name, algorithm=ALGORITHM, input=data))
            seen.add(signature)

    # Complete three-tech subset in each category, crossed with agenda,
    # forbidden choice and retained current choice. Include global ties.
    for category, mask, preferred, current in product(range(4), range(8), range(4), (0, 2)):
        current_models = [0] * 4
        current_models[category] = current
        policy = category * 3 + preferred if preferred else 0
        add(f"gates-{category}-{mask}-agenda{preferred}-current{current}",
            current=current_models, known_tech_mask=mask << (3 * category), agenda=policy)
        if preferred:
            add(f"gates-{category}-{mask}-ban{preferred}-current{current}",
                current=current_models, known_tech_mask=mask << (3 * category), opposition=policy)

    for priorities, fight, population, relation in product(product(range(2), repeat=4),
            (-1, 0, 1), ([1], [6], [7, 14], [8, 15, 32]), ("truce", "vendetta")):
        add("strategy-{}-f{}-p{}-{}".format("".join(map(str, priorities)), fight,
                ".".join(map(str, population)), relation),
            priorities=list(priorities), fight=fight, population=population, relation=relation,
            known_tech_mask=0x451)  # mixed options in all four categories

    for mask, relation, earlier, slot in product((0x200, 0x400, 0x450, 0xFFF),
            ("none", "pact", "treaty", "truce", "vendetta"), (0, 4, 24), (1, 7)):
        add(f"rival-{mask}-{relation}-{earlier}-slot{slot}", slot=slot, relation=relation,
            known_tech_mask=mask, rival_mind_control_total=earlier, current=[1, 1, 1, 1])

    # Conflicting mandates and larger bases with all technologies.
    for category, agenda, opposition, population in product(range(4), (1, 2, 3), (1, 2, 3),
                                                            ([1], [6, 14, 15])):
        add(f"mandate-{category}-{agenda}-{opposition}-p{len(population)}",
            known_tech_mask=0xFFF, population=population, agenda=category * 3 + agenda,
            opposition=category * 3 + opposition)
    for rating, priority, mask, fight in product(range(1, 11),
            ([0, 0, 0, 0], [1, 0, 1, 0], [0, 1, 0, 1]), (0x492, 0xFFF), (-1, 1)):
        add(f"rating{rating}-p{''.join(map(str, priority))}-tech{mask}-f{fight}",
            focus_rating=rating, priorities=priority, known_tech_mask=mask, fight=fight)
    return dict(version=1, name="AI social policy recommendations and comparison scores", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "ai-strategy-social.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
