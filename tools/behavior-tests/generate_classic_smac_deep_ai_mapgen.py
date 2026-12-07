"""Build the Classic AI and map matrix from deterministic synthetic inputs."""

import json
from pathlib import Path

import generate_ai_mapgen_design as design
import generate_ai_mapgen_score as score
import generate_ai_mapgen_tech as tech
import generate_ai_mapgen_zoc as zoc
from classic_smac_deep.ai_design import TABLES


def generate():
    cases = []
    for group in (design, score, tech, zoc):
        for case in group.generate()["cases"]:
            values = case["input"]
            if values.get("expansion"):
                continue
            if case["algorithm"] in TABLES:
                count = TABLES[case["algorithm"]][1]
                if any(row["slot"] >= count for row in values["components"]):
                    continue
            cases.append(case)
    return dict(version=1, name="Classic AI technology, design, rankings and zones of control",
                cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-deep-ai-mapgen.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
