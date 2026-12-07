"""Build the directed friction, mood and patience boundary matrices."""

from itertools import permutations, product
import json
from pathlib import Path

from diplomacy_probe.friction_original import ALGORITHM


def generate():
    cases = []

    def add(case_id, **options):
        values = dict(owner=1, partner=7, cache_owner=1, cache_partner=7, friction=10,
                      cached=10, status=0, reverse_status=0, deltas=[0])
        cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values | options})

    # All pact/treaty/vendetta/surrender combinations with deliberately
    # asymmetric relationships. Include cache values on both sides of zero.
    bits = (1, 2, 0x10, 0x02000000)
    for mask, cached in product(range(16), range(-21, 33)):
        status = sum(bit for i, bit in enumerate(bits) if mask & (1 << i))
        add(f"status-{mask}-cached-{cached}", cached=cached, status=status | 8,
            reverse_status=(sum(bits) ^ status) | 4)

    for stored, delta, pair in product((0, 1, 10, 19, 20), (-21, -2, -1, 0, 1, 2, 21),
                                       ((1, 7), (7, 1), (6, 7), (1, 6), (-1, -1))):
        add(f"change-{stored}-{delta}-cache-{pair[0]}-{pair[1]}", friction=stored,
            cache_owner=pair[0], cache_partner=pair[1], cached=stored,
            deltas=[delta, -delta, 1], status=2, reverse_status=0x02000001)

    for owner, partner in permutations(range(1, 8), 2):
        add(f"directed-{owner}-{partner}", owner=owner, partner=partner, cache_owner=owner,
            cache_partner=partner, cached=-5, status=0x80000002, reverse_status=0x11,
            deltas=[25, -50, 25])
    return {"version": 1, "name": "Directed friction, mood and patience", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "diplomacy-probe-friction.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
