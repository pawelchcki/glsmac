"""Generate project site, facility, slider and stockpile matrices for three bases."""

import json
from itertools import product
from pathlib import Path

from smax_expansion.projects_original import ALGORITHM, PROJECTS, PROJECT_SITES


def generate():
    cases = []
    sites = tuple(PROJECT_SITES)

    def add(case_id, projects, *, owner=3, intake=19, psych=0, labs=5,
            facilities=(), minerals=0, current=False, previous=False):
        cases.append({
            "id": case_id, "algorithm": ALGORITHM,
            "input": {"owner": owner, "intake": intake, "psych": psych, "labs": labs,
                      "projects": {name: projects.get(name, "unbuilt") for name in PROJECTS},
                      "facilities": list(facilities), "mineral_surplus": minerals,
                      "current_stockpile": current, "previous_stockpile": previous},
        })

    # Every independent combination of the four economy/laboratory project
    # sites and physical bank presence. The paired lab projects can stack.
    for positions in product(("unbuilt", "local", "same_owner", "foreign"), repeat=4):
        grid, elevator, theory, collider = positions
        for bank in (False, True):
            add("sites-" + "-".join(positions) + f"-bank{int(bank)}",
                {"planetary_energy_grid": grid, "space_elevator": elevator,
                 "theory_of_everything": theory, "supercollider": collider},
                facilities=["energy_bank"] if bank else [])

    # Independent Cloudbase and Grid host placement in each of seven factions.
    for owner, grid, cloud in product(range(1, 8), sites, sites):
        add(f"redundant-f{owner}-{grid}-{cloud}",
            {"planetary_energy_grid": grid, "cloudbase_academy": cloud},
            owner=owner, intake=11, labs=2, psych=3)

    # Mineral rounding, destroyed host and switching to or from Stockpile.
    amounts = (-32, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 15, 16, 17, 31, 32, 63, 64, 127, 255)
    for grid, minerals, current, previous in product(sites, amounts, (False, True), (False, True)):
        add(f"stockpile-{grid}-m{minerals}-{int(current)}{int(previous)}",
            {"planetary_energy_grid": grid}, minerals=minerals, current=current, previous=previous,
            intake=2, labs=0)

    # All legal allocations with local research projects, a remote Grid and
    # a local Elevator. Compare low, odd and high incomes.
    for psych, labs, intake in product(range(11), range(11), (1, 17, 10000)):
        if psych + labs <= 10:
            add(f"allocation-p{psych}-l{labs}-e{intake}",
                {"planetary_energy_grid": "same_owner", "space_elevator": "local",
                 "supercollider": "local", "theory_of_everything": "local"},
                intake=intake, psych=psych, labs=labs, facilities=["biology_lab", "network_node"])

    facilities = ("energy_bank", "network_node", "biology_lab", "fusion_lab", "research_hospital")
    for mask, grid, intake in product(range(32), ("local", "foreign"), (0, 23)):
        add(f"stack-{mask:02x}-{grid}-e{intake}", {"planetary_energy_grid": grid,
            "theory_of_everything": "local", "space_elevator": "local"},
            intake=intake, psych=2, labs=3,
            facilities=[facility for i, facility in enumerate(facilities) if mask & (1 << i)])

    return {"version": 1, "name": "SMAX Secret Projects, base energy and facility redundancy",
            "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "smax-expansion-projects.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
