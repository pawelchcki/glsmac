#!/usr/bin/env python3
"""Trace original Standard and Full map zoom controls at 800×600."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_map_zoom_original as zoom


CASES = Path(__file__).with_name("cases") / "crossfire-map-zoom-presets.json"
CONTRACT = "ui.crossfire_map_zoom_presets.v1"
compact = zoom.compact


def fingerprint():
    digest = sha256(zoom.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def paint_scene(image, vision, base, unit, name):
    anchor = zoom.large_zoom.anchor
    label_color = {anchor.BASE_LABEL_COLOR}
    labels = zoom.setup.paint.color_bands(image, compact.ANCHOR_SCOPE, label_color, gap=0)
    base_bounds, production = None, None
    if labels:
        # The fixture has one visible city. Read its painted name independently
        # of its native name and measure the production caption separately.
        base_bounds = labels[0]
        if anchor.read_name(image, vision, base_bounds) != name.upper():
            raise zoom.VisionError("original zoom preset city name has not settled")
        left, _, right, bottom = base_bounds
        production = zoom.setup.text(image, vision,
                                     (max(0, left - 12), bottom, min(image.width, right + 12), bottom + 17),
                                     label_color)
        # At the smaller preset the opening parenthesis can OCR as a brace.
        if production["label"] == "{GOV: FORMERS)":
            production["label"] = "(GOV: FORMERS)"
        if production["label"] != "(GOV: FORMERS)":
            raise zoom.VisionError("original zoom preset production caption has not settled")
    scout_bounds = compact.optional_bounds(image, compact.ANCHOR_SCOPE, {anchor.SCOUT_HIGHLIGHT_COLOR})
    if base_bounds and scout_bounds is None:
        raise zoom.VisionError("waiting for the original Scout highlight's lit phase")
    return {
        "base_label": actor_anchor(base, name.upper(), base_bounds),
        "production_label": production,
        "scout_highlight": actor_anchor(unit, "Scout Patrol highlight", scout_bounds),
        "hud": compact.read_hud(image, vision),
    }


def actor_anchor(actor, label, bounds):
    return {"id": actor["id"], "label": label, "tile_xy": [actor["x"], actor["y"]],
            "tile_offset_bytes": actor["tile_offset_bytes"], "bounds": bounds, "visible": bounds is not None}


def observe(driver, image, vision, step, opened, reserves, identities, prior):
    state = compact.registry.hud.map_state(driver)
    world = state["world"]
    if world != opened["world"] or state["owner_energy"] != reserves["1"]:
        raise ProtocolError("original zoom preset changed the observed native world")
    selection = {key: state[key] for key in ("active_mode", "active_unit_runtime_id", "modal_state")}
    submenu = step["view"] == "map-menu"
    menu_open = step["view"] != "map"
    if selection != {"active_mode": opened["active_mode"],
                     "active_unit_runtime_id": opened["active_unit_runtime_id"],
                     "modal_state": int(submenu)}:
        raise zoom.VisionError("original native selection or Map submenu has not settled")
    colors = image.crop((4, 181, 133, 345)).getcolors(129 * 164)
    if (sum(count for count, pixel in colors if pixel in zoom.menu.HEADER_BACKGROUND) > 2000) != menu_open:
        raise zoom.VisionError("original zoom preset parent menu has not settled")
    base, unit, name, camera = zoom.large_zoom.anchor.native_scene(driver, world, identities.state(world, "core"))
    if prior:
        old = prior["camera"]
        changed = camera["zoom_factor"] != old["zoom_factor"]
        if changed != step.get("expect_change", False):
            raise zoom.VisionError(f"original zoom change has not settled at {step['id']}: {camera}")
    return {
        "native_selection": selection,
        "camera": camera,
        "menu": zoom.painted_menu(image, vision, submenu) if menu_open else None,
        "scene": None if submenu else paint_scene(image, vision, base, unit, name),
    }


def capture(args, case, folder, adapter_sha):
    spec = case["input"]
    if spec["viewport"] != list(zoom.setup.SIZE):
        raise ProtocolError("original zoom presets require a physical 800×600 display")
    opening, = read_json(zoom.MINIMAP)["observations"]
    with ExitStack() as cleanup:
        audio = cleanup.enter_context(zoom.sink.private_sink(folder))
        driver = zoom.small.start_small(args, folder)
        cleanup.callback(driver.close)
        driver.env.update(PULSE_SERVER=audio["PULSE_SERVER"], PULSE_SINK=zoom.sink.SINK)
        vision = zoom.setup.MenuVision()
        cleanup.callback(vision.close)
        display = zoom.small.device(driver)
        maps = driver.work / "game/maps"
        for path in maps.glob("*"):
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = zoom.original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        zoom.small.launch_original(driver, spec["video_mode"])
        zoom.setup.start_world(driver, vision, folder, spec["seed"])
        compact.move_pointer(driver, compact.NEUTRAL)
        opened = compact.registry.hud.map_state(driver)
        world = opened["world"]
        reserves = compact.energy.read_savings(driver)
        if (world, reserves) != (opening["output"]["world"], opening["output"]["energy_reserves"]):
            raise ProtocolError("original zoom preset fixture differs from its frozen opening")
        trace, identities = [], zoom.original.Identity(world)
        for step in spec["steps"]:
            prior = trace[-1] if trace else None
            action = zoom.perform(driver, step, prior, world) if prior else None
            identifier = step["id"]
            point = zoom.setup.settle(driver, vision, folder / f"{identifier}.png",
                                      lambda image: observe(driver, image, vision, step, opened, reserves,
                                                            identities, prior))
            if compact.energy.read_savings(driver) != reserves:
                raise ProtocolError(f"original zoom preset changed a guarded treasury at {identifier}")
            trace.append({"id": identifier, "action": action, **point})
            print(f"{identifier}: zoom {point['camera']['zoom_factor']}", file=sys.stderr, flush=True)
        if zoom.small.device(driver) != display:
            raise ProtocolError("original display changed during zoom presets")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=adapter_sha,
                        map_sha256=sha256(terrain).hexdigest(), ocr_version=vision.version,
                        ocr_model_sha256=vision.model_sha256)
    return metadata, {"space": zoom.spatial.VIEWPORT_SPACE, "size": list(zoom.setup.SIZE), "desktop": display,
                      "audio_route": "private-null-sink", "world": world, "energy_reserves": reserves, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original compact Map zoom presets case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="map-zoom-presets-", dir=args.artifacts))
    print(f"Private original zoom preset captures: {folder}", file=sys.stderr, flush=True)
    source = fingerprint()
    metadata, output = capture(args, case, folder, source)
    if fingerprint() != source:
        raise ProtocolError("original zoom preset recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, zoom.VisionError) as error:
        sys.exit(f"Original compact zoom preset capture failed: {error}")
