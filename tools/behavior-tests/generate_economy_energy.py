#!/usr/bin/env python3
"""Generate synthetic energy, allocation, facility and headquarters matrices."""
from itertools import product
import json
from pathlib import Path

from economy.economy_energy_original import ALGORITHM, validate_input

BASE = dict(width=64, flat=False, base_xy=[2, 4], hq_xy=[2, 4], faction_id=1,
            efficiency=4, intake=37, convoy_in=0, convoy_out=0, psych_tenths=2,
            labs_tenths=4, facilities=[])
MULTIPLIERS = ("energy_bank", "network_node", "research_hospital", "fusion_lab",
               "quantum_lab", "tree_farm", "hybrid_forest")


def generate():
    cases = []
    def add(case_id, **kwargs):
        data = dict(BASE, **kwargs)
        validate_input(data)
        cases.append({"id": case_id, "algorithm": ALGORITHM, "input": data})

    for psych in range(11):
        for labs in range(11 - psych):
            for intake in (0, 1, 4, 5, 6, 9, 10, 11, 9998, 9999, 10000):
                add(f"split-{psych}-{labs}-{intake}", psych_tenths=psych,
                    labs_tenths=labs, intake=intake)

    for mask, intake in product(range(1 << len(MULTIPLIERS)), (11, 37)):
        add(f"facilities-{mask}-{intake}", intake=intake,
            facilities=[name for i, name in enumerate(MULTIPLIERS) if mask & (1 << i)])
    for name, intake in product(("biology_lab", "hologram_theatre", "nanohospital"), range(1, 11)):
        add(f"extra-{name}-{intake}", facilities=[name], intake=intake)

    for width, flat, efficiency, creche in product((32, 64, 128), (False, True),
                                                   (-6, -4, -3, 0, 3, 4, 8), (False, True)):
        for place, hq in (("absent", None), ("self", [2, 4]), ("diagonal", [7, 9]),
                          ("horizontal", [width // 2, 4]), ("seam", [width - 2, 4])):
            add(f"hq-{width}-{int(flat)}-{efficiency}-{int(creche)}-{place}", width=width,
                hq_xy=hq, flat=flat, efficiency=efficiency,
                facilities=["childrens_creche"] if creche else [])

    for efficiency, labs in product(range(-6, 9), range(11)):
        add(f"imbalance-{efficiency}-{labs}", labs_tenths=labs, psych_tenths=0,
            efficiency=efficiency, intake=101)
    for owner, (incoming, outgoing) in product(range(1, 8), ((0, 7), (0, 8), (9, 4), (128, 128))):
        add(f"convoy-{owner}-{incoming}-{outgoing}", faction_id=owner, intake=7,
            convoy_in=incoming, convoy_out=outgoing, hq_xy=None, efficiency=0)
    return {"version": 1, "name": "Base energy allocation", "cases": cases}


if __name__ == "__main__":
    target = Path(__file__).with_name("cases") / "economy-energy.json"
    target.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
