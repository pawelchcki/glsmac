"""Generate posted purchase prices, exchanges, loan decisions and map trade offers."""

from itertools import permutations, product
import json
from pathlib import Path

from diplomacy_deep.trade_original import ALGORITHM


def build_suite():
    cases = []
    common = dict(first=1, second=2, seed=3)
    energy = dict(mode="energy", turn=10, energy=[0, 100], status=[2, 2], commerce=[2, 2],
                  rank=[2, 3], tech_rank=[2, 3], balance=[0, 0], payment=[0, 0],
                  patience=0, reputation=0, counter=6, rival="OTHER", choice=0)
    purchase = dict(mode="purchase", turn=50, owners=4, offered=10, weights=[3, 5, 2, 4],
                    energy=[1000, 300], status=[3, 3], tech_rank=[10, 19], rank=[2, 4],
                    high_price=False, rival_hostile=False, counter=4, rival="OTHER", wants=-1)

    def add(name, defaults, **changes):
        cases.append({"id": name, "algorithm": ALGORITHM, "input": common | defaults | changes})

    for credits, commerce, choice, rep in product(
        (0, 18, 19, 20, 21, 28, 29, 30, 31, 38, 39, 40, 41, 101, 505, 1001),
        (1, 2, 3), (0, 1), (-2, 0, 8, 10),
    ):
        add(f"loan-{credits}-{commerce}-{choice}-{rep}", energy,
            energy=[0, credits], commerce=[2, commerce], choice=choice, reputation=rep)

    for status, counter, debt, rival in product((0, 2, 3, 8, 0x12, 0x22, 0x02000003),
                                                (1, 4, 6), ((0, 0), (1, 0), (0, 1)),
                                                ("MORGAN", "OTHER")):
        add(f"elig-{status}-{counter}-{debt[0]}-{debt[1]}-{rival}", energy,
            status=[3, status], energy=[101, 100], balance=list(debt), payment=[7, 9],
            counter=counter, rival=rival, choice=1)

    for credits, rank, tech_rank, patience, status in product(
        (39, 40, 41, 49, 50, 51, 101, 201), (3, 4), (2, 3), (1, 2), (2, 3),
    ):
        add(f"gift-{credits}-{rank}-{tech_rank}-{patience}-{status}", energy,
            energy=[25, credits], counter=1, status=[3, status],
            rank=[2, rank], tech_rank=[2, tech_rank], patience=patience)

    for turn, owners, high, hostile, pact in product((1, 7, 8, 9, 64, 65, 200, 400),
                                                     (4, 12, 28, 124, 252), (False, True),
                                                     (False, True), (False, True)):
        add(f"price-{turn}-{owners}-{int(high)}-{int(hostile)}-{int(pact)}", purchase,
            turn=turn, owners=owners, high_price=high, rival_hostile=hostile,
            status=[3 if pact else 2, 2], energy=[20000, 0])

    for credits, counter, rank, tech_rank in product((0, 99, 100, 101, 124, 125, 126, 1000),
                                                   (1, 4, 5), (1, 3), (9, 10, 11, 18, 19)):
        add(f"cash-{credits}-{counter}-{rank}-{tech_rank}", purchase, energy=[credits, 0],
            rank=[2, rank], tech_rank=[10, tech_rank], counter=counter)

    for offered, wants, rival in product((-1, 0, 10, 88), (-1, 1), ("OTHER", "UNIV")):
        add(f"offer-{offered}-{wants}-{rival}", purchase, offered=offered, wants=wants, rival=rival)

    for friction, forward, reverse, captured, hostility, rival in product(
        (0, 17, 18, 19), (0, 1), (2, 0x20, 0x8000), (0, 1), (0, 1), ("OTHER", "UNIV"),
    ):
        add(f"exchange-gate-{friction}-{forward}-{reverse}-{captured}-{hostility}-{rival}",
            {"mode": "exchange_gate"}, friction=friction, status=[forward, reverse],
            captured=captured, hostility=hostility, rival=rival)

    for mask, strength, rule in product(range(64), (0, 1, 7), (False, True)):
        rows = []
        for i, tech in enumerate((0, 10, 12, 32, 63, 88)):
            owners = (2 if mask & (1 << i) else 4)
            if not (i % 3):
                owners |= 8
            rows.append({"tech": tech, "owners": owners, "weights": [i, strength, 5 - i, strength]})
        add(f"analysis-{mask}-{strength}-{int(rule)}", {"mode": "exchange"},
            turn=90, rows=rows, no_trade=rule)

    for first, second in permutations(range(1, 8), 2):
        add(f"mixed-ownership-{first}-{second}", {"mode": "exchange"},
            turn=90, first=first, second=second, no_trade=False, rows=[
                {"tech": t, "owners": o, "weights": [2, 2, 2, 2]} for t, o in
                ((0, 0), (4, 1 << first), (8, 1 << second), (88, (1 << first) | (1 << second)))
            ])
        for friction, pact in product((-1, 0, 1, 4, 5), (0, 1)):
            tiles = [{"visible": visible, "items": 0xF00F, "known": [
                (0x1111 << i) & 0xFFFF for i in range(7)]} for visible in
                (0, 1 << first, 1 << second, (1 << first) | (1 << second), 0xFE)]
            add(f"maps-{first}-{second}-{friction}-{pact}", {"mode": "maps"}, first=first,
                second=second, status=[2 | pact, 2], history=[8, 16], patience=1,
                friction=friction, tiles=tiles)
    return {"version": 1, "name": "Technology, loan, energy gift and map negotiation", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "diplomacy-deep-trade.json"
    path.write_text(json.dumps(build_suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
