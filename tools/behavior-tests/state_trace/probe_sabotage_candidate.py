"""Compare the mounted Operations Director and the live Hive base at ten sabotaging-probe checkpoints."""

import argparse
import json
from pathlib import Path
import tempfile
import sys

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))
import fast


def replay(runtime):
    case = json.loads((DIRECTORY / "cases/probe-sabotage.json").read_text())["cases"][0]
    rows = json.loads((DIRECTORY / "observations/smacx-gog-2.0-probe-sabotage.json").read_text())["observations"]
    checkpoints = next(r["output"]["checkpoints"] for r in rows if r["id"] == case["id"])
    suite = next(s for s in fast.load_catalog(fast.DEFAULT_CATALOG)["suites"] if s["id"] == "base-probe-sabotage")
    with tempfile.TemporaryDirectory() as work:
        snapshot = Path(work) / "scripts.json"
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        result = fast.run_suite(suite, runtime.resolve(), snapshot, Path(work), 120)
        output = (Path(work) / "base-probe-sabotage.log").read_text()
        if result["status"] != "passed":
            raise ValueError(output)
    records = [json.loads(line.split("SABOTAGE_STATE ", 1)[1]) for line in output.splitlines() if "SABOTAGE_STATE " in line]
    if [r[0] for r in records] != [cp["id"] for cp in checkpoints]:
        raise ValueError("Missing or reordered Operations Director stages")
    reference = checkpoints[0]["state"]
    for row, cp in zip(records, checkpoints, strict=True):
        checkpoint, stage, labels, selected, footer, messages, actor, minerals, project, turn, caption = row
        native = cp["state"]
        paint = native["probe_ui"]
        choices = paint.get("choices", [])
        expected_labels = []
        for choice in choices:
            percentages = choice.get("percentages")
            suffix = "   (" + ", ".join(f"{n}%" for n in percentages) + ")" if percentages else ""
            expected_labels.append(choice["label"] + suffix)
        native_scout = next((u for u in native["units"] if u["prototype_id"] == 6), None)
        team = [native_scout["x"], native_scout["y"], native["probe_context"]["probe"]["native_morale"]] if native_scout else []
        hive = next(b for b in native["bases"] if b["owner"] == "player:2")
        expected = (
            paint["view"].replace("mission-selected", "mission"), expected_labels,
            next((i for i, choice in enumerate(choices) if choice["selected"]), None),
            sorted(c["label"] for c in paint.get("controls", [])),
            team, hive["resources"]["minerals"], hive["project"]["name"].upper().replace("-", "_"),
            native["turn"], paint.get("caption", {}).get("label", ""),
        )
        observed = stage, labels, selected, sorted(footer), actor, minerals, project, turn, caption
        if observed != expected:
            raise ValueError(f"{checkpoint}: {observed!r} != {expected!r}")
        glyphs = paint.get("messages", [paint["network"]] if "network" in paint else [])
        if any(m["label"] not in " ".join(messages) for m in glyphs):
            raise ValueError(f"{checkpoint}: message fragments differ: {messages}")
        for key in ("bases", "research", "players", "sabotage_bases"):
            if native[key] != reference[key]:
                raise ValueError(f"{checkpoint}: original external {key} guard changed")
        if native["diplomacy"]["relationships"] != reference["diplomacy"]["relationships"]:
            raise ValueError(f"{checkpoint}: original relationship state changed")
    print(f"{len(records)}/{len(checkpoints)} headquarters sabotage choices, probabilities, reports, actor and production checkpoints match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    replay(parser.parse_args().runtime)
