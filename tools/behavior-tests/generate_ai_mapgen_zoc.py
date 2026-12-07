"""Generate zone-of-control probes with explicit tile coordinates and ordered vehicle stacks."""

from itertools import product
import json
from pathlib import Path

from ai_mapgen.zoc_original import ALGORITHM


def generate():
    cases = []
    seen = set()

    def add(name, occupants, *, at=(6, 4), altitude=3, flat=False, base=None,
            multiplayer=False, observer=1, relations=None):
        data = dict(observer=observer, flat=flat, multiplayer=multiplayer, at=list(at),
                    altitude=altitude, base_owner=base, occupants=occupants,
                    relations=relations if relations is not None else ["none"] * 8)
        key = json.dumps(data, sort_keys=True)
        if key not in seen:
            cases.append(dict(id=name, algorithm=ALGORITHM, input=data))
            seen.add(key)

    def vehicle(invisible=False, visible_to=0):
        return dict(invisible=invisible, visible_to=visible_to)

    def tile(at, owner, level=3, base=False, stack=None):
        return dict(at=list(at), owner=owner, altitude=level, base=base,
                    stack=[vehicle()] if stack is None else stack)

    add("empty-land", [])
    add("empty-ocean", [], altitude=2)
    ring = [(4, 4), (5, 3), (6, 2), (7, 3), (8, 4), (7, 5), (6, 6), (5, 5)]
    for i, pos in enumerate(ring):
        for owner, policy, kind in product(range(8), ("none", "pact", "treaty", "vendetta"),
                                          ("base", "vehicle", "both")):
            relations = ["none"] * 8
            relations[owner] = policy
            cell = tile(pos, owner, base=kind != "vehicle", stack=[] if kind == "base" else None)
            add(f"ring-{i}-f{owner}-{policy}-{kind}", [cell], relations=relations)

    # Every pair competes for the same query. Swap the lower and higher owners.
    for i in range(len(ring)):
        for j in range(i + 1, len(ring)):
            for a, b in ((2, 6), (6, 2)):
                for first_base in (False, True):
                    cells = [tile(ring[i], a, base=first_base, stack=[] if first_base else None),
                             tile(ring[j], b)]
                    add(f"pair-{i}-{j}-owners{a}{b}-base{int(first_base)}", cells)

    for observer, multi, own_base, query, neighbor, pattern in product(
        (1, 7), (False, True), (None, 0, 6), (2, 3), (2, 3), range(6)
    ):
        hidden = vehicle(True)
        visible = vehicle(True, 1 << observer)
        foreign_visible = vehicle(True, 1 << (7 if observer == 1 else 1))
        stacks = ([vehicle()], [hidden], [visible], [foreign_visible], [hidden, visible],
                  [hidden, foreign_visible, vehicle()])
        cell = tile((8, 4), 4, neighbor, stack=stacks[pattern])
        add(f"visibility-f{observer}-mp{int(multi)}-base{own_base}-h{query}{neighbor}-s{pattern}",
            [cell], altitude=query, base=own_base, multiplayer=multi, observer=observer)

    # Actual tile pairs include opposite map edges, top/bottom rows and distant decoys.
    pairs = [((0, 2), (10, 2)), ((11, 3), (1, 3)), ((0, 0), (11, 1)), ((11, 7), (0, 6)),
             ((6, 0), (6, 6)), ((7, 7), (7, 1)), ((0, 0), (2, 0)), ((2, 4), (8, 4))]
    for i, (query, source) in enumerate(pairs):
        for flat, query_alt, source_alt in product((False, True), (0, 2, 3, 7), (0, 2, 3, 7)):
            add(f"edge-{i}-flat{int(flat)}-alt{query_alt}{source_alt}",
                [tile(source, 7, source_alt)], at=query, altitude=query_alt, flat=flat)
    return dict(version=1, name="Four zone-of-control queries on synthetic occupied maps", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "ai-mapgen-zoc.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
