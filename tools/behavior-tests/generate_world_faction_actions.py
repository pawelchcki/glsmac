"""Generate matrices for the original probe and Council helpers."""

from itertools import product
import json
from pathlib import Path


def score_cases():
    scores = (0, 1, 9, 10, 11, 15, 16, 17, 26, 27, 31, 32, 99, 100,
              159, 160, 161, 319, 320, 321, 999, 1000, 65535, 1000000)
    for index, (difficulty, rivalry, score) in enumerate(product(range(6), (False, True), scores)):
        yield {"id": f"score-d{difficulty}-r{int(rivalry)}-p{score}",
               "algorithm": "score.endgame_rating.v1",
               "input": {"faction_id": 1 + index % 7, "difficulty": difficulty,
                         "intense_rivalry": rivalry, "score_points": score}}


def objective_cases():
    profiles = ("empty", "own", "rival", "mixed")
    for index, (roster, population, credits, alive, all_bases, count_pop, count_energy) in enumerate(
            product(profiles, (1, 127), (0, 37, 1000000), (False, True), (False, True),
                    (False, True), (False, True))):
        if roster == "empty" and population != 1:
            continue
        faction = 1 + index % 7
        rival = 1 + faction % 7
        owners = {"empty": (), "own": (faction,), "rival": (rival,),
                  "mixed": (faction, rival, faction, 0)}[roster]
        bases = [{"owner": owner, "objective": slot < 2,
                  "population": population if slot == 0 else slot * 2}
                 for slot, owner in enumerate(owners)]
        vehicles = [{"owner": owner, "objective": slot != 2} for slot, owner in enumerate(owners)]
        yield {"id": (f"objective-{roster}-p{population}-e{credits}-a{int(alive)}"
                      f"-b{int(all_bases)}-p{int(count_pop)}-e{int(count_energy)}"),
               "algorithm": "score.scenario_objective_count.v1",
               "input": {"faction_id": faction, "bases": bases, "vehicles": vehicles,
                         "energy_credits": credits, "alive": alive, "all_bases": all_bases,
                         "count_population": count_pop, "count_credits": count_energy}}


def suite():
    cases = []
    seen = set()

    def add(algorithm, family, data):
        key = (algorithm, json.dumps(data, sort_keys=True))
        if key not in seen:
            seen.add(key)
            cases.append({"id": f"{family}-{len(cases):04d}", "algorithm": f"world.{algorithm}.v1",
                          "input": data})

    for morale, difficulty, rating, base, enhanced, hsa in product(
            range(7), range(-1, 4), (-4, -2, -1, 0, 2, 4), ("absent", "ordinary", "covert_ops"),
            (False, True), (False, True)):
        add("probe_success", "odds", dict(morale=morale, difficulty=difficulty, probe_rating=rating,
            target_faction=1 + morale, base=base, enhanced=enhanced, hunter_seeker=hsa))

    defaults = dict(population=3, energy=0, prior_control=0, difficulty=3, human_attacker=True,
                    former_owner=False, stapled=False, pact=False, hq="absent", state="normal",
                    grievance="none", garrison="empty", facilities=[])
    for hq, garrison, facilities, stapled in product(
            ("absent", "target", "near", "far", "seam"), ("empty", "combat", "encrypted_combat", "encrypted_former"),
            ([], ["creche"], ["genejack"], ["punishment"], ["creche", "punishment"], ["creche", "genejack"]),
            (False, True)):
        add("base_mind_control_cost", "quote", dict(defaults, hq=hq, garrison=garrison,
            facilities=facilities, stapled=stapled))
    for pop, energy, prior in product((1, 2, 7, 16, 127), (0, 1, 15, 16, 799, 100000), (0, 3, 4, 5, 127)):
        add("base_mind_control_cost", "treasury", dict(defaults, population=pop, energy=energy, prior_control=prior))
    for diff, human, pact, former, state, grievance in product(
            range(6), (False, True), (False, True), (False, True),
            ("normal", "riots", "golden_age"), ("none", "revenge", "atrocity")):
        add("base_mind_control_cost", "diplomacy", dict(defaults, difficulty=diff, human_attacker=human,
            pact=pact, former_owner=former, state=state, grievance=grievance, energy=913))

    for faction in range(1, 8):
        add("council_votes", "no-bases", dict(faction=faction, bases=[], guild_base=-1,
            immortality_base=-1, alien=False, expansion=True, vote_bonus=-1))
    for pop, guild, clinic, bonus, alien, expansion in product(
            (1, 2, 3, 6, 31, 127), (-1, 0, 1), (-1, 0, 1), (-1, 0, 1, 2, 4), (False, True), (False, True)):
        faction = 1 + pop % 7
        bases = [dict(owner=faction, population=pop), dict(owner=1 + faction % 7, population=11),
                 dict(owner=faction, population=2)]
        add("council_votes", "ballot", dict(faction=faction, bases=bases, guild_base=guild,
            immortality_base=clinic, alien=alien, expansion=expansion, vote_bonus=bonus))
    cases.extend(score_cases())
    cases.extend(objective_cases())
    return {"version": 1, "name": "world-faction-actions", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "world-faction-actions.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n")
