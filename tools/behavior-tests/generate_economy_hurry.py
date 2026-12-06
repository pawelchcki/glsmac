#!/usr/bin/env python3
"""Generate the synthetic stock, project, rating and payment matrices for base hurry."""

from itertools import product
import json
from pathlib import Path

from economy.economy_hurry_original import ALGORITHM, ITEMS, validate


def suite():
    cases = []

    def add(identity, **inputs):
        values = dict(faction_id=1, difficulty=2, map_size_level=2, cost_rows=8,
                      industry=0, minerals=0, early_threshold=10, faction_hurry_percent=100,
                      credits=100000, item=1, voice_built=False, payment=None)
        values.update(inputs)
        validate(values)
        cases.append(dict(id=identity, algorithm=ALGORITHM, input=values))

    for item, stock, percent in product(ITEMS, (0, 1, 9, 10, 11, 39, 40, 41, 79, 80),
                                        (50, 100, 125, 200)):
        add(f"stock.{item}.{stock}.{percent}", item=item, minerals=stock, faction_hurry_percent=percent)
    for item, rating, size in product((1, -7, -70), range(-8, 9), range(5)):
        add(f"industry.{item}.{rating}.{size}", item=item, industry=rating, map_size_level=size)
    for item, slot, difficulty in product((1, -7, -106), range(1, 8), range(6)):
        add(f"human.{item}.{slot}.{difficulty}", item=item, faction_id=slot,
            difficulty=difficulty, minerals=23)
    for item, threshold, voice in product((0, -68, -70), (0, 1, 9, 10, 20, 40), (False, True)):
        for stock in sorted({max(0, threshold-1), threshold, threshold+1}):
            add(f"early.{item}.{threshold}.{int(voice)}.{stock}", item=item,
                early_threshold=threshold, minerals=stock, voice_built=voice)
    for item, stock, payment in product(ITEMS, (0, 9, 10, 40), (0, 1, 2, 7, 10, 31, 32, "full")):
        add(f"pay.{item}.{stock}.{payment}", item=item, minerals=stock, payment=payment)
    for balance, entered in product((0, 1, 7, 10, 11, 22), (0, 7, 10, 11, 22)):
        add(f"partial.{balance}.{entered}", credits=balance, payment=entered, minerals=9)
    add("formers.partial", cost_rows=2, map_size_level=0, minerals=9, credits=11, payment=10)
    add("formers.full", cost_rows=2, map_size_level=0, minerals=9, credits=111, payment="full")
    return {"version": 1, "name": "economy-hurry", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "cases/economy-hurry.json"
    path.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
