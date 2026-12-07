"""Replay the compact Standard/Full presets through mounted controls and native camera policy."""

import json
from pathlib import Path

from pr110_replay import Checkpoint, read_cases, run_suite


def read_trace(log, tag, step_ids):
    marker = "] " + tag + " "
    rows = [json.loads(line.split(marker, 1)[1]) for line in log.splitlines() if marker in line]
    if [row[0] for row in rows] != step_ids:
        raise ValueError(f"{tag} has missing, duplicated, or reordered checkpoints")
    return dict(rows)


def replay(runtime: Path):
    [(case, reference)] = read_cases("crossfire-map-zoom-presets")
    steps = case["input"]["steps"]
    ids = [step["id"] for step in steps]
    log = run_suite(runtime, "map-presentation")
    trace = read_trace(log, "PRESET_STEP", ids)
    worlds = read_trace(log, "PRESET_WORLD", ids)
    counts = {}
    for step, expected in zip(steps, reference["trace"], strict=True):
        point = step["id"]
        check = Checkpoint(case["id"], point)
        if expected["id"] != point:
            raise ValueError(f"Original checkpoints out of order at {point}")
        actual = trace[point]
        action = expected["action"]
        if action and "input_viewport_point" in action:
            check.equal("pointer coordinates", actual["input"]["point"], action["input_viewport_point"])
            check.equal("hit control", actual["input"]["target"], action["target"].replace("-", " ").upper())
        else:
            check.equal("input key", actual["input"], action and action["key"])

        camera = actual["camera"]
        for field in ("zoom_factor", "pixels_per_tile_xy", "pixels_per_half_tile_xy", "target_tile_xy", "pixel_origin_xy", "top_left_tile_xy"):
            check.equal(f"camera.{field}", camera[field], expected["camera"][field])
        check.equal("unit focus and modal state", actual["selection"], expected["native_selection"])
        menu = actual["menu"]
        recorded_menu = expected["menu"]
        check.equal("parent visible", menu["open"], recorded_menu is not None)
        cascade = recorded_menu and recorded_menu["cascade"]
        check.equal("Map cascade visible", menu["child"], cascade is not None)
        if recorded_menu:
            for header, row in zip(menu["headers"], recorded_menu["headers"], strict=True):
                check.equal(f"header.{row['id']}", header, [row["label"], row["selected"], row["bounds"]])
        if cascade:
            check.equal("cascade.bounds", menu["bounds"], cascade["bounds"])
            for button, row in zip(menu["rows"], cascade["rows"], strict=True):
                check.equal(f"row.{row['index']}", [button["bounds"], button["separator"]],
                            [row["bounds"], row.get("separator", False)])
                if 2 <= row["index"] <= 7:
                    check.equal(f"zoom binding.{row['index']}", [button["label"], button["shortcut"]],
                                [row["label"], row["shortcut"]])

        scene = expected["scene"]
        if scene:
            actors = actual["actors"]
            for field, role in (("scout", "scout_highlight"), ("base", "base_label")):
                check.equal(f"{role}.tile", actors[field], scene[role]["tile_xy"])
            check.equal("base name", actors["name"], scene["base_label"]["label"])
            if scene["production_label"]:
                check.equal("production caption", actors["caption"], scene["production_label"]["label"])
            for bounds, field in zip(actors["bounds"], ("base_label", "production_label", "scout_highlight"), strict=True):
                recorded = scene[field]
                check.equal(f"{field}.bounds", bounds or None, recorded and recorded["bounds"])
            for field in ("menu", "commlink", "hud_anchor", "mission_year", "turn_complete"):
                check.equal(f"hud.{field}.label", actual["hud"][field], scene["hud"][field]["label"])
            for field in ("turn_complete_button", "campaign_pane"):
                check.equal(f"hud.{field}.bounds", actual["hud"][field], scene["hud"][field]["bounds"])

        native = worlds[point]
        for field in ("map", "turn"):
            check.equal(f"world.{field}", native["world"][field], reference["world"][field])
        for table, index in (("players", "id"), ("units", "runtime_id"), ("bases", "runtime_id")):
            key = lambda item: item[index]
            measured = sorted(native["world"][table], key=key)
            original = sorted(reference["world"][table], key=key)
            for record, wanted in zip(measured, original, strict=True):
                check.equal(f"world.{table}.{wanted[index]}", record, wanted)
        check.equal("energy reserves", native["energy_reserves"], reference["energy_reserves"])
        counts[point] = check.count
    return {case["id"]: counts}
