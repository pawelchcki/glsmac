"""Generate controlled penalty, charter and major-atrocity escalation fixtures."""

from itertools import permutations, product
import json
from pathlib import Path

from diplomacy_probe.atrocity_original import ALGORITHM


def generate():
    cases = []
    seen = set()

    def add(case_id, **options):
        values = dict(actor=1, victim=7, event="ordinary", actor_human=False, difficulty=3,
                      repeals=0, reinstatements=0, sunspots=0, skip_initial_check=True,
                      skip_species_check=True, actor_status=8, victim_status=8, victim_agenda=0,
                      atrocities=0, major_atrocities=0, blemishes=0, gifts=0, sanctions=0)
        values.update(options)
        key = tuple(values.values())
        if key not in seen:
            cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values})
            seen.add(key)

    for difficulty, count, force, prior in product(range(6),
            (0, 1, 4, 5, 11, 12, 15, 16, 19, 20, 23, 24, 27, 28, 31, 32, 33),
            (False, True), (False, True)):
        add(f"escalation-d{difficulty}-n{count}-force{int(force)}-prior{int(prior)}",
            difficulty=difficulty, atrocities=count, skip_initial_check=force,
            actor_status=8 | (0x40000 if prior else 0), actor_human=True, sanctions=31)

    for blemishes, gifts, prior in product((0, 3, 4, 5, 6, 95, 96, 97, 98, 99, 100, 101),
                                           (0, 1, 5, 6, 7, 96, 97, 98, 99, 100, 101), (False, True)):
        add(f"major-b{blemishes}-gift{gifts}-prior{int(prior)}", event="major",
            blemishes=blemishes, gifts=gifts, actor_status=8 | (0x80000 if prior else 0),
            victim_status=0x80000001, victim_agenda=0x80000200, major_atrocities=2, sanctions=31)

    for event, votes, spots, species, reverse in product(
            ("ordinary", "major"), ((0, 0), (1, 0), (0, 1), (2, 2)), (0, 4), (False, True),
            (0x10, 0x40000, 0x80000, 0xFFFFFFFF)):
        add(f"gates-{event}-{votes[0]}-{votes[1]}-spots{spots}-skip{int(species)}-v{reverse}",
            event=event, repeals=votes[0], reinstatements=votes[1], sunspots=spots,
            skip_species_check=species, victim_status=reverse, victim_agenda=1,
            atrocities=4, major_atrocities=1, sanctions=40, blemishes=9)

    for actor, victim in permutations(range(1, 8), 2):
        add(f"distinct-{actor}-{victim}", actor=actor, victim=victim, actor_status=2,
            victim_status=0x02100001, victim_agenda=0x81, actor_human=True, atrocities=4)
    return {"version": 1, "name": "Two-party atrocity penalties and reputation", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "diplomacy-probe-atrocity.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
