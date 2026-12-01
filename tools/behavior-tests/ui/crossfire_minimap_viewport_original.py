#!/usr/bin/env python3
"""Trace original compact World and Detail Map controls, pointers and camera anchors."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import minimap_pick_original as minimap
from state_trace import original
from ui import crossfire_city_viewport_original as city
from ui import crossfire_datalinks_viewport_original as setup
from ui import crossfire_menu_viewport_original as small
from ui import energy_banks_locations_original as energy
from ui import lower_hud_widget_tree_original as registry
from ui import original_audio_monitor as sink
from ui import spatial
from ui.vision import VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-minimap-viewport.json"
OPENING = UI / "observations/smacx-gog-2.0-crossfire-city-viewport.json"
LARGE = minimap.CASES.parents[1] / "observations/smacx-gog-2.0-minimap-pick-locations.json"
CONTRACT = "ui.crossfire_minimap_viewport.v1"
ANCHOR_SCOPE = (0, 0, 800, 342)
WHITE = {(255, 255, 255)}
LAND = {(80, 65, 51)}
SELECTED_BLUE = (120, 164, 212)
SURFACES = ("world-map", "detail-map")
TITLES = {"world-map": "WORLD MAP", "detail-map": "DETAIL MAP"}
TOOLTIP_AREAS = {"world-map": (674, 544, 740, 559), "detail-map": (730, 544, 796, 559)}
NEUTRAL = [400, 30]


def fingerprint():
    digest = sha256(city.fingerprint().encode() + registry.fingerprint().encode() + minimap.zoom.fingerprint().encode())
    for path in (Path(__file__), CASES, OPENING, LARGE, Path(minimap.__file__), Path(energy.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def widget_projection(driver, identities, surface):
    nodes = registry.read_tree(driver, identities)
    layout = {node["id"]: node for node in nodes}
    visible = [name for name in SURFACES if layout[name]["subtree_visible"]]
    if visible != [surface]:
        raise VisionError("original compact lower map surface has not switched")
    projection = {}
    for name in (*SURFACES, *(f"{name}-control" for name in SURFACES)):
        node = layout[name]
        projection[name] = {"native_bounds": node["viewport_bounds"], "visible": node["subtree_visible"]}
    return projection


def read_tooltip(image, vision, expected):
    # Tooltips have a horizontal white top stroke at y544. The home camera
    # frame sometimes touches the next row and stays measurable from its left edge.
    candidates = []
    for name in SURFACES:
        left, top, right, bottom = TOOLTIP_AREAS[name]
        if sum(image.getpixel((x, top)) in WHITE for x in range(left, right)) >= 64:
            candidates.append(name)
    if candidates != ([expected] if expected else []):
        raise VisionError("original compact map tooltip has not settled")
    if not candidates:
        return None
    location = setup.text(image, vision, TOOLTIP_AREAS[expected], WHITE, TITLES[expected])
    return {"label": location["label"], "bounds": location["bounds"], "control": f"{expected}-control"}


def paint_surface(image, widgets, name, hover, frame):
    window = widgets[name]["native_bounds"]
    if name == "world-map":
        paint = None
        if not hover:
            try:
                paint = minimap.painted_world_frame(image, window)
            except VisionError:
                if frame:
                    raise
            if (paint is not None) != frame:
                raise VisionError("original compact World Map frame presence differs")
        land = city.bounds(image, window, LAND)
        measurement = None if hover else "viewport-frame-pixels"
    else:
        paint = city.bounds(image, window, {minimap.DETAIL_GRID})
        land = None
        measurement = "grid-line-pixels"
    return {"label": TITLES[name], "native_bounds": window, "painted_bounds": paint, "terrain_bounds": land,
            "measurement": measurement, "marked": paint is not None if measurement else None}


def paint_controls(image, widgets, active):
    result = {}
    for name in SURFACES:
        identity = f"{name}-control"
        window = widgets[identity]["native_bounds"]
        _, top, right, _ = window
        selected = image.getpixel((right - 1, top + 2)) == SELECTED_BLUE
        if selected != (name == active) or not widgets[identity]["visible"]:
            raise VisionError("original compact lower map icon highlight has not settled")
        result[identity] = {"label": TITLES[name], "native_bounds": window,
                            "bounds": city.bounds(image, window, registry.MAP_PALETTE), "selected": selected}
    return result


def optional_bounds(image, box, palette):
    if palette.isdisjoint(image.crop(box).getdata()):
        return None
    return city.bounds(image, box, palette)


def paint_anchors(image, vision, base, unit, name, expected, sample_scout=True):
    labels = setup.paint.color_bands(image, ANCHOR_SCOPE, {minimap.anchors.BASE_LABEL_COLOR}, gap=0)
    matches = []
    for bounds in labels:
        try:
            if minimap.anchors.read_name(image, vision, bounds) == name.upper():
                matches.append(bounds)
        except VisionError:
            continue
    if len(matches) != int(expected):
        raise VisionError("original anchor name has not settled")
    name_pixel_bounds = matches[0] if matches else None
    scout = optional_bounds(image, ANCHOR_SCOPE, {minimap.anchors.SCOUT_HIGHLIGHT_COLOR}) if sample_scout else None
    if sample_scout and (scout is not None) != expected:
        raise VisionError("original Scout highlight is still blinking or outside the main viewport")
    if scout and (scout[2] - scout[0] > 30 or scout[3] - scout[1] > 40):
        raise VisionError("original map has an additional visible Scout highlight region")
    project = None
    if name_pixel_bounds:
        left, _, right, bottom = name_pixel_bounds
        project = setup.text(image, vision, (max(0, left - 12), bottom, min(image.width, right + 12), bottom + 17),
                             {minimap.anchors.BASE_LABEL_COLOR}, "(GOV: FORMERS)")
    return {
        "base_label": {"label": name.upper(), "id": base["id"], "tile_xy": [base["x"], base["y"]],
                       "tile_offset_bytes": base["tile_offset_bytes"], "bounds": name_pixel_bounds,
                       "visible": name_pixel_bounds is not None},
        "scout_highlight": {"label": "Scout Patrol highlight", "id": unit["id"], "tile_xy": [unit["x"], unit["y"]],
                            "tile_offset_bytes": unit["tile_offset_bytes"], "bounds": scout,
                            "sampled": sample_scout, "visible": (scout is not None) if sample_scout else None},
        "production_label": project,
    }


def read_hud(image, vision, overlay_possible=False):
    data = setup.read_map(image, vision)
    data["commlink"] = setup.text(image, vision, (689, 360, 785, 382), setup.HUD_TEXT, "COMMLINK")
    data["turn_complete_button"] = {"bounds": city.bounds(image, (556, 400, 798, 430), setup.HUD_TEXT)}
    data["mission_year"] = setup.text(image, vision, (561, 558, 674, 577), {(60, 148, 124)}, "MISSION YEAR 2101")
    coordinates = setup.text(image, vision, (186, 509, 238, 528), {(116, 156, 56)})
    if not re.fullmatch(r"[({]\s*19\s*,\s*67\s*\)", coordinates["label"]):
        raise VisionError("original compact selected tile label does not show (19, 67)")
    data["hud_anchor"] = {**coordinates, "label": "(19, 67)"}
    data["campaign_pane"] = None if overlay_possible else {
        "bounds": registry.hud.frame(image, (552, 396, 799, 597), registry.hud.GREEN_OUTLINE),
    }
    return data


def observe(driver, image, vision, world, ids, identities, step):
    base, unit, name, camera = minimap.anchors.native_scene(driver, world, ids.state(world, "core"))
    if (camera["target_tile_xy"], camera["zoom_factor"], camera["pixels_per_tile_xy"]) != (
        step["camera"], 0, [96, 48]
    ):
        raise VisionError("original compact camera target or zoom has not settled")
    surface = step["surface"]
    widgets = widget_projection(driver, identities, surface)
    hover = step.get("hover")
    toolbar_settle = step.get("toolbar_settle", False)
    return {
        "camera": camera, "widgets": widgets,
        "surface": paint_surface(image, widgets, surface, hover, step.get("frame", True)),
        "controls": paint_controls(image, widgets, surface),
        "tooltip": None if toolbar_settle else read_tooltip(image, vision, hover),
        "tooltip_sampled": not toolbar_settle,
        "hud": read_hud(image, vision, hover or toolbar_settle),
        **paint_anchors(image, vision, base, unit, name, step["anchor"], sample_scout=not hover),
    }


def move_pointer(driver, position):
    subprocess.run(["xdotool", "mousemove", *map(str, position)], env=driver.env, check=True, timeout=10)


def perform(driver, step, previous):
    if "key" in step:
        original.base.raw_key(driver, step["key"])
        return {"key": step["key"]}
    if step.get("away"):
        move_pointer(driver, NEUTRAL)
        return {"pointer": NEUTRAL}
    if "point" in step:
        point = step["point"]
        left, top, right, bottom = previous["surface"]["native_bounds"]
        if not (left <= point[0] < right and top <= point[1] < bottom):
            raise ProtocolError("declared original pointer misses the active map pane")
        driver.click(*point)
        move_pointer(driver, NEUTRAL)
        return {"click": point, "target": previous["surface"]["label"]}
    surface = step.get("hover", step.get("button"))
    identity = f"{surface}-control"
    left, top, right, bottom = previous["controls"][identity]["bounds"]
    point = [(left + right) // 2, (top + bottom) // 2]
    if "hover" in step:
        move_pointer(driver, point)
        return {"pointer": point, "target": identity}
    driver.click(*point)
    move_pointer(driver, NEUTRAL)
    return {"click": point, "target": identity}


def capture(args, case, folder):
    spec = case["input"]
    if spec["viewport"] != list(city.SIZE):
        raise ProtocolError("original compact minimap requires a physical 800×600 X display")
    prior, = read_json(OPENING)["observations"]
    large, = read_json(LARGE)["observations"]
    with ExitStack() as close:
        audio = close.enter_context(sink.private_sink(folder))
        driver = small.start_small(args, folder)
        close.callback(driver.close)
        driver.env["PULSE_SERVER"] = audio["PULSE_SERVER"]
        driver.env["PULSE_SINK"] = sink.SINK
        vision = setup.MenuVision()
        close.callback(vision.close)
        display = small.device(driver)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        small.launch_original(driver, spec["video_mode"])
        setup.start_world(driver, vision, folder, spec["seed"])
        move_pointer(driver, NEUTRAL)
        opened = registry.hud.map_state(driver)
        world = opened["world"]
        reserves = energy.read_savings(driver)
        if world != prior["output"]["world"] or world != large["output"]["world"]:
            raise ProtocolError("original compact and larger viewport minimap openings have different actor worlds")
        player_selection = (opened["active_mode"], opened["active_unit_runtime_id"], opened["modal_state"])
        if player_selection != (1, 0, 0) or reserves["1"] != opened["owner_energy"]:
            raise ProtocolError("original compact lower map requires its ready selected Scout")
        trace, identities, ids = [], {}, original.Identity(world)
        for step in spec["steps"]:
            action = perform(driver, step, trace[-1]) if trace else None
            identity = step["id"]
            point = setup.settle(driver, vision, folder / f"{identity}.png",
                                 lambda image: observe(driver, image, vision, world, ids, identities, step))
            if registry.hud.map_state(driver) != opened or energy.read_savings(driver) != reserves:
                raise ProtocolError(f"original compact minimap action changed a guarded native field at {identity}")
            trace.append({"id": identity, "action": action, **point})
        if small.device(driver) != display:
            raise ProtocolError("original display changed during compact minimap navigation")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                        map_sha256=sha256(terrain).hexdigest(), ocr_version=vision.version,
                        ocr_model_sha256=vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": list(city.SIZE), "desktop": display,
                      "audio_route": "private-null-sink", "world": world, "energy_reserves": reserves,
                      "native_selection": {"mode": player_selection[0], "unit_runtime_id": player_selection[1]},
                      "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original compact minimap case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-minimap-viewport-800-", dir=args.artifacts))
    print(f"Private original compact lower map captures: {folder}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, folder)
    if initial != metadata["adapter_sha256"] or initial != fingerprint():
        raise ProtocolError("original compact minimap recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px minimap capture failed: {error}")
