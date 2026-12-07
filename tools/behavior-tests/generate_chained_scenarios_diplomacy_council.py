"""Build the bilateral dispute, Council and probe scenario matrix."""

from itertools import product
import json
from pathlib import Path

from chained_scenarios.diplomacy_council_original import ALGORITHM, EVENTS, PROPOSALS, TREATIES


def generate():
    cases = []
    for treaty, event, prior, repeals, delta, proposal, population, tech in product(
            TREATIES, EVENTS, (19, 20), (0, 1), (-11, 6), PROPOSALS, (4, 12), (False, True)):
        inputs = dict(treaty=treaty, event=event, prior_atrocities=prior, charter_repeals=repeals,
                      friction_delta=delta, proposal=proposal, target_population=population,
                      probe_tech=tech)
        case_id = f"{treaty}-{event}-n{prior}-r{repeals}-d{delta}-p{proposal}-pop{population}-tech{int(tech)}"
        cases.append({"id": case_id, "algorithm": ALGORITHM, "input": inputs})
    return {"version": 1, "name": "Bilateral treaty and atrocity through Council and probe pricing",
            "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "chained-scenarios-diplomacy-council.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
