"""Generate Planet Buster defense, blast and victim-selection fixtures."""

from itertools import product
import json
from pathlib import Path

from combat_tactical import crater
from combat_tactical.planetary_original import ALGORITHM, CENTERS, FACILITIES, OFFSETS

ROOT = Path(__file__).resolve().parent


def build():
    cases = []
    def add(stage, **values):
        cases.append(dict(id=f"{stage}-{len(cases):04d}", algorithm=ALGORITHM, input=dict(stage=stage, **values)))

    for (pods, used), (site, owner), seed in product(
            ((0,0), (1,0), (1,1), (2,0), (2,1), (2,2), (5,0), (5,4)),
            [(site, owner) for site in FACILITIES for owner in ((2,) if site == "absent" else (1,2,3))],
            (0, 1, 3, 17, 319, 32767)):
        for center, wrap in (([8,8], False), ([0,0], False), ([0,0], True)):
            add("interception", pods=pods, used=used, flechette=site, owner=owner, seed=seed, center=center, wrap=wrap)
    for reactor, center, wrap, occupant in product(range(1,5), CENTERS, (False,True), ("empty","vehicle","base")):
        for i, offset in enumerate(OFFSETS if occupant != "empty" else [(0,0)]):
            add("blast", reactor=reactor, plan="buster", center=list(center), wrap=wrap,
                occupant=occupant, owner=1+i%3, offset=list(offset))
    for reactor in range(1,5):
        add("blast", reactor=reactor, plan="conventional", center=[8,8], wrap=True,
            occupant="empty", owner=2, offset=[0,0])
    for b, u, prior, repealed, difficulty in product((-1,2,3), (-1,2,3), (0,1,7), (False,True), (0,3,5)):
        if (b,u) != (-1,-1) or (prior,repealed,difficulty) == (0,False,0):
            add("atrocity", base_owner=b, unit_owner=u, prior_major=prior, repealed=repealed, difficulty=difficulty)
    for values in crater.rows():
        add(**values)
    return dict(version=1, name="Planet Buster defense and blast", cases=cases)


if __name__ == "__main__":
    (ROOT/"cases/combat-tactical-planetary.json").write_text(json.dumps(build(), indent=2)+"\n", encoding="utf-8")
