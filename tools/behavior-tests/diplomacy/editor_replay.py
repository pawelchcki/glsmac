"""Semantic replay of recorded classic editor controls, with native edit events.

The original click points select equivalent candidate controls. Pixels, lower
HUD tool state and unrelated menu rows are outside this projection.
"""
import json
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "ui"
# Frozen original input points determine the user action independently of the
# observed selection, checkbox bitmap, or closed-session contact status.
ACTIONS = {
    (25, 538): "", (25, 466): "", (233, 11): "f.menu_action(0);",
    (229, 373): "f.row(1);", (510, 402): "f.button('OK');",
    (950, 539): "f.drawer();", (290, 431): "f.menu_action(17);",
    (241, 336): "f.row(1);", (664, 484): "f.button('Cancel');",
    (360, 484): "f.button('OK');", (525, 228): "f.toggle(0);",
    (176, 242): "f.row(1);", (166, 227): "f.row(0);", (525, 300): "f.toggle(3);",
    (797, 570): "f.button('OK');", (607, 570): "f.button('Clear');",
    (290, 451): "f.menu_action(18);", (224, 241): "f.toggle(0);",
    (663, 499): "f.button('Cancel');", (359, 499): "f.button('OK');",
    (290, 471): "f.menu_action(19);", (224, 373): "f.toggle(8);",
}


def projection(point):
    view = point["view"]
    if view == "commlink":
        rows = point["paint"][view]["contacts"]
        return {"contacts": ",".join(
            row["name"]["label"].split(". ", 1)[1] +
            ("   " + row["status"]["label"] if row["status"] else "") for row in rows
        )}
    if view not in ("chooser", "diplomacy", "personality", "strategy"):
        return {}
    block = point["paint"][view]
    fields = {"title": block["title"]["label"]}
    if view in ("chooser", "diplomacy"):
        rows = block["rows" if view == "chooser" else "partners"]
        (fields["selected"],) = (row["label"] for row in rows if row["selected"])
        fields["rows"] = ",".join(row["label"] for row in rows)
    if view != "chooser":
        options = block["flags" if view == "diplomacy" else "options"]
        fields["labels"] = ",".join(row["label"] for row in options)
        fields["checks"] = "".join("1" if row["checked"] else "0" for row in options)
    return fields


def editor_cases():
    for suite in ("classic-scenario-diplomacy", "classic-faction-personality-strategy"):
        case, = json.loads((UI / "cases" / f"{suite}.json").read_text())["cases"]
        reference, = json.loads((UI / "observations" / f"smac-gog-{suite}.json").read_text())["observations"]
        assert case["id"] == reference["id"]
        script = ["const behavior = #include('./_behavior');", f"behavior.scenario('{case['id']}', () => {{",
                  "const f = #include('./_diplomacy_editor_replay')();"]
        expected = []
        steps = case["input"]["steps"]
        for index, (step, point) in enumerate(zip(steps, reference["output"]["trace"], strict=True)):
            assert (step["id"], step["view"]) == (point["id"], point["view"])
            for click in step.get("clicks", [step.get("click")]):
                script.append(ACTIONS[tuple(click)])
            fields = projection(point)
            if fields:
                for key in fields:
                    script.append(f"#print('DIP {index} {key} ' + f.inspect('{key}'));")
                expected.append((index, point["id"], fields))
        script.append("f.retire(); }); behavior.finish();")
        yield case["id"], "\n".join(script), expected
