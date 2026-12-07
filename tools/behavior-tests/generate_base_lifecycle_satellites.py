"""Build population-cap, project-ownership and independent resource matrices."""

from itertools import product
import json
from pathlib import Path

from base_lifecycle.satellites_original import ALGORITHM, HOSTS, RESOURCES


def suite():
    cases = []
    seen = set()

    def add(label, owner, slot, pop, complex_, elevator, academy, counts):
        key = (owner, slot, pop, complex_, elevator, academy, counts)
        if key in seen:
            return
        seen.add(key)
        data = dict(owner=owner, base_slot=slot, population=pop, aerospace_complex=complex_,
                    space_elevator=elevator, cloudbase_academy=academy,
                    satellites=dict(zip(RESOURCES, counts, strict=True)))
        cases.append(dict(id=label, algorithm=ALGORITHM, input=data))

    for pop, complex_ in product((1, 2, 3, 5, 6, 7, 16, 63, 126, 127), (False, True)):
        edges = sorted({0, 1, 2, 3, pop-1, pop, pop+1, 2*pop-2, 2*pop-1, 2*pop, 2*pop+1, 1024})
        for count in edges:
            for resource in range(4):
                counts = [0] * 4
                counts[resource] = count
                add(f"cap-{pop}-{int(complex_)}-{count}-{RESOURCES[resource]}",
                    1, 0, pop, complex_, "unbuilt", "unbuilt", tuple(counts))
    profiles = ((1, 2, 3, 4), (5, 7, 9, 0), (12, 13, 14, 17), (0, 0, 0, 31))
    for owner, complex_, elevator, academy, i in product(range(1, 8), (False, True), HOSTS, HOSTS, range(4)):
        add(f"host-{owner}-{int(complex_)}-{elevator}-{academy}-{i}", owner, owner,
            7, complex_, elevator, academy, profiles[i])
    return dict(version=1, name="Orbital resource contributions before worked tiles", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "base-lifecycle-satellites.json"
    path.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
