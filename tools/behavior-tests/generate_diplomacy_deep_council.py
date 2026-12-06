"""Generate Council agenda, cooling-off period, AI ballot and vote-purchase matrices."""

from itertools import product
import json
from pathlib import Path

from diplomacy_deep.council_original import ALGORITHM, RELATIONS


def build_suite():
    cases = []
    baseline = dict(caller=2, governor=-1, populations=[7, 9, 8, 3, 5, 1, 2], turn=100)
    agenda = dict(mode="agenda", prerequisites=[-1, *range(1, 10), -2], known_mask=2047,
                  passes=[0] * 11, last_call=-9999, last_proposal=-9999, interval=20,
                  diplomatic_victory=True, alien_mask=0, game_done=False, override=False)

    def add(name, settings, **overrides):
        cases.append({"id": name, "algorithm": ALGORITHM, "input": baseline | settings | overrides})

    # Cross the rule for each resolution against its own prerequisites and historical votes.
    for p, history, tech in product(range(10), range(6), range(4)):
        passes = [0] * 11
        passes[p] = history % 3
        paired = {3: 4, 4: 3, 6: 5, 8: 9, 9: 8}.get(p)
        if paired is not None:
            passes[paired] = history // 2
        # Identical states on unpaired resolutions are avoided by varying the governor.
        prerequisites = list(agenda["prerequisites"])
        prerequisites[p] = (-2, -1, p, p)[tech]
        add(f"agenda-p{p}-history{history}-tech{tech}", agenda, proposal=p, passes=passes,
            governor=(-1, 2)[history // 3], prerequisites=prerequisites,
            known_mask=2047 & ~(1 << p) if tech == 2 else 2047)

    for p, colony, victory, alien, game_done in product((0, 1), (6, 8, 9), (0, 1), (0, 4), (0, 1)):
        add(f"leadership-{p}-{colony}-{victory}-{alien}-{game_done}", agenda,
            proposal=p, populations=[8, colony, 8, 1, 1, 1, 1], diplomatic_victory=bool(victory),
            alien_mask=1 << alien if alien else 0, game_done=bool(game_done))
    for p, governor, elapsed, since_resolution, override in product(
            (0, 2, 7), (-1, 1, 2), (0, 9, 10, 11, 19, 20, 21), (0, 19, 20, 21), (False, True)):
        add(f"interval-{p}-{governor}-{elapsed}-{since_resolution}-{int(override)}",
            agenda, proposal=p, governor=governor, last_call=100-elapsed,
            last_proposal=100-since_resolution, override=override)
    add("all-proposals-disabled", agenda, proposal=2, prerequisites=[-2] * 11)
    add("no-owned-prerequisite", agenda, proposal=9, prerequisites=list(range(11)), known_mask=0)

    vote = dict(mode="vote", fight=0, priorities=[0]*4, commerce=[0]*7, coast=[3]*7,
                weapon_tech_owners=[0, 0], relations=["neutral"]*7, commitments=[0]*7)
    for p, profile, commitment, turn in product(range(10), range(6), (0, 1, 2), (99, 100, 101)):
        # Rotate voter identities through the relation profiles and vary rank, coast and commerce.
        caller = profile + 1
        relations = list(RELATIONS)
        pledges = [0] * 7
        if commitment:
            pledges[0] = (2 if commitment == 1 else 7) if p == 0 else -commitment
            pledges[6] = 1 if p == 0 else -3
        add(f"ballot-{p}-{profile}-{commitment}-{turn}", vote, proposal=p, caller=caller, turn=turn,
            governor=(-1, 1, 2)[profile % 3], fight=profile%3-1,
            relations=[relations[(profile+i)%len(relations)] for i in range(7)],
            priorities=[(profile >> bit) & 1 for bit in (1, 0, 2, 1)],
            coast=[(profile+i)%5 for i in range(7)], commerce=[(profile+2*i)%9 for i in range(7)],
            weapon_tech_owners=[2 << profile, (2 << profile) | 2], commitments=pledges)
    for p, first, second in product((8, 9), (0, 4, 32, 36), (0, 4, 32, 36)):
        add(f"charter-weapons-{p}-{first}-{second}", vote, proposal=p,
            weapon_tech_owners=[first, second])

    buy = dict(mode="purchase", seller=7, fight=0, fear=0, credits=100, finance=[8, 2, 5, 4],
               relation="neutral", requested_vote=-1, offer_weights=[])
    for p, relation, side, count in product(range(1, 10), RELATIONS, (-1, -2), range(5)):
        add(f"purchase-{p}-{relation}-{side}-{count}", buy, proposal=p, relation=relation,
            requested_vote=side, offer_weights=[[0, 2*i+1, 2, 1] for i in range(count)])
    for credits, income, fear, turn in product((0, 1, 4, 5, 9, 10, 999), (0, 1, 2, 3, 6),
                                                (0, 1, 2, 3), (7, 8, 9)):
        add(f"purchase-finance-{credits}-{income}-{fear}-{turn}", buy, proposal=2, credits=credits,
            fear=fear, turn=turn, finance=[income, 2, 4, income],
            offer_weights=[[1, 0, 2, 0], [1, 2, 3, 4]], governor=7)
    for credits, turn in product(range(0, 1001, 25), (1, 8, 9, 17, 33, 65)):
        add(f"purchase-tech-bundle-{credits}-{turn}", buy, proposal=2, credits=credits,
            finance=[0, 0, 0, 0], turn=turn, offer_weights=[[1, 1, 1, 1]] * 4)
    for candidate, governor, seller_pop, relation in product(range(1, 8), (-1, 2, 7), (7, 8, 9, 10),
                                                              ("neutral", "pact", "surrendered_pact")):
        add(f"purchase-election-{candidate}-{governor}-{seller_pop}-{relation}", buy, proposal=0,
            requested_vote=candidate, governor=governor, relation=relation,
            populations=[7, 9, 8, 1, 1, 1, seller_pop], offer_weights=[[2, 1, 0, 3]])
    return {"version": 1, "name": "Council proposal eligibility, AI ballots and vote-purchase terms",
            "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "diplomacy-deep-council.json"
    path.write_text(json.dumps(build_suite(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
