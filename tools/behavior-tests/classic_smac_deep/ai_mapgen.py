"""Dispatch Classic AI, map and scoring probes using their shared public contracts."""

from ai_mapgen import design_original, score_original, tech_original, zoc_original
from classic_smac.runtime import run
from classic_smac_deep import ai_design, ai_score, ai_tech, ai_zoc
from protocol import ProtocolError

FUNCTIONS = {
    **{algorithm: [fn, ai_design.HAS_TECH] for algorithm, fn in ai_design.FUNCTIONS.items()},
    ai_zoc.ALGORITHM: [*ai_zoc.FUNCTIONS, ai_zoc.VEH_AT],
    ai_score.ALGORITHM: [ai_score.SCORE, *ai_score.DEPS, ai_score.RANKINGS, *ai_score.RANK_DEPS],
    ai_tech.ALGORITHM: [ai_tech.VALUATION, ai_tech.CHOOSER, *ai_tech.COMPONENTS,
                        *ai_tech.VALUE_HELPERS, *ai_tech.SELECTION_HELPERS],
}


def validate(algorithm, data):
    case = {"algorithm": algorithm, "input": data}
    if algorithm in ai_design.FUNCTIONS:
        design_original.validate_case(case)
        count = ai_design.TABLES[algorithm][1]
        if any(row["slot"] >= count for row in data["components"]):
            raise ProtocolError("component slot outside Classic table")
    elif algorithm == ai_zoc.ALGORITHM:
        zoc_original.validate_case(case)
    elif algorithm == ai_score.ALGORITHM:
        score_original.validate_case(case)
    elif algorithm == ai_tech.ALGORITHM:
        tech_original.validate_case(case)
    else:
        raise ProtocolError("unknown Classic AI/map contract")
    if data.get("expansion"):
        raise ProtocolError("Classic requires expansion disabled")


def probe(oracle, algorithm, data):
    if algorithm in ai_design.FUNCTIONS:
        return ai_design.record_case(oracle, algorithm, data)
    if algorithm == ai_zoc.ALGORITHM:
        return ai_zoc.record_case(oracle, algorithm, data)
    if algorithm == ai_score.ALGORITHM:
        return ai_score.observe(oracle, data)
    if algorithm == ai_tech.ALGORITHM:
        return ai_tech.observe(oracle, data)
    raise ProtocolError("unknown Classic AI/map contract")


if __name__ == "__main__":
    raise SystemExit(run(probe, FUNCTIONS, validate))
