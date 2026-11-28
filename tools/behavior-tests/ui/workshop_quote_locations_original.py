#!/usr/bin/env python3
"""Measure actual viewport pixel locations of the original Workshop Upgrade quote."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from protocol import ProtocolError, load_request, write_response
from ui import spatial
from ui import workshop_quote_locations_contract as contract
from ui import workshop_upgrade_original as upgrade
from ui.vision import VisionError


GREEN_OUTLINE = (49, 78, 44)
PORTRAIT_OUTLINE = (30, 53, 30)
TEXT_INK = (92, 124, 188)
CHOICE_HIGHLIGHT = {(120, 164, 212), (104, 140, 196)}
BLACK_INK = (0, 0, 0)
SHELL_SEARCH = (143, 230, 881, 547)


def fingerprint():
    digest = hashlib.sha256(upgrade.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), Path(spatial.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def dialog_shell(image, before, outline):
    from PIL import ImageChops, ImageDraw

    delta = ImageChops.difference(image, before).crop(SHELL_SEARCH)
    red, green, blue = delta.split()
    changed = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(
        lambda value: 1 if value else 0
    )
    seed = ((outline[0] + outline[2]) // 2 - SHELL_SEARCH[0], outline[1] - SHELL_SEARCH[1])
    if changed.getpixel(seed) != 1:
        raise VisionError("Original Workshop quote outline did not differ from its pre-dialog frame")
    # Clicking Upgrade also highlights its underlying Workshop button. That
    # paint is disconnected from the actual quote and is outside its bounds.
    ImageDraw.floodfill(changed, seed, 2)
    component = changed.point(lambda value: 255 if value == 2 else 0).getbbox()
    bounds = [value + SHELL_SEARCH[index % 2] for index, value in enumerate(component)]
    if (any(measured == limit for measured, limit in zip(bounds, SHELL_SEARCH, strict=True))
            or not contract.contains(bounds, outline)):
        raise VisionError("Original Workshop quote outline and exterior do not form a contained region")
    return bounds


def locate(image, before, quote, ocr):
    if image.size != (1024, 768) or before.size != image.size:
        raise ProtocolError("Original Workshop quote geometry requires the declared viewport")
    found = []

    def element(identity, role, label, bounds, measurement, parent=None, **extra):
        found.append({"id": identity, "role": role, "label": label, "bounds": bounds,
                      "measurement": measurement, "parent": parent, **extra})

    def painted(box, colors):
        return spatial.measure_bounds(image, box, lambda pixel: pixel in colors)

    outline = painted((160, 251, 862, 513), {GREEN_OUTLINE})
    shell = dialog_shell(image, before, outline)
    element("dialog", "dialog", quote["caption"], shell, "painted-composite-component")
    element("dialog-outline", "frame", "Dialog inset outline", outline, "painted-frame", "dialog")
    title = painted((174, 263, 848, 292), {GREEN_OUTLINE})
    element("title-panel", "panel", "Title panel", title, "painted-frame", "dialog-outline")
    element("caption", "caption", quote["caption"],
            painted((355, 270, 670, 287), {TEXT_INK}), "glyph-pixels", "title-panel")
    portrait = painted((175, 291, 381, 416), {PORTRAIT_OUTLINE})
    element("portrait", "image", "Operations Director illustration", portrait, "painted-frame", "dialog-outline")
    body = painted((381, 291, 849, 366), {GREEN_OUTLINE})
    element("message-panel", "panel", "Upgrade message panel", body, "painted-frame", "dialog-outline")
    for index, (top, bottom) in enumerate(((296, 317), (317, 338), (337, 359))):
        ink = painted((386, top, 846, bottom), {TEXT_INK})
        element(f"message-line-{index}", "text", quote["lines"][index], ink, "glyph-pixels", "message-panel")
    for index, (top, bottom, ink_width, name) in enumerate((
        (425, 448, 429, "Cancel upgrade"), (448, 472, 510, "Confirm upgrade")
    )):
        box = (174, top, 848, bottom)
        choice = painted(box, spatial.CONTROL_FILL)
        selected = quote["selected"] == index
        identity = f"choice-{index}"
        element(identity, "option", name, choice, "painted-control", "dialog-outline", selected=selected)
        ink = painted((choice[0] + 1, choice[1] + 2, ink_width, choice[3] - 1), {BLACK_INK})
        element(f"{identity}-label", "text", name, ink, "glyph-pixels", identity)
        if selected:
            highlight = painted(box, CHOICE_HIGHLIGHT)
            element("choice-highlight", "selection-highlight", name, highlight,
                    "painted-highlight", identity, selected=True)
    button = painted((174, 476, 848, 501), spatial.CONTROL_FILL)
    label = upgrade.production.read_text(image, (494, 481, 527, 497), BLACK_INK, ocr)
    if label != "OK":
        raise VisionError("Original Workshop quote OK label was obscured")
    element("ok", "button", label, button, "painted-control", "dialog-outline")
    element("ok-label", "text", label, painted((494, 481, 527, 497), {BLACK_INK}), "glyph-pixels", "ok")
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": found}


def park_pointer(driver):
    subprocess.run(["xdotool", "mousemove", "20", "20"], env=driver.env, check=True,
                   stdout=driver.log, stderr=driver.log, timeout=5)


def capture(driver, observer, vision, directory):
    production = upgrade.production
    startup = production.creation.stock.startup
    startup.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    initial = upgrade.add_upgrade_state(driver, production.observe(driver, directory / "initial-map.png", "initial", vision, 1))
    human, = [row for row in initial["world"]["players"] if row["is_human"]]
    if (human["id"], human["owned_tech_ids"], initial["energy"]["1"]) != (1, [1, 3], 111):
        raise ProtocolError("Original Workshop quote fixture did not initialize")
    checkpoints = []
    baseline = None
    for name, control, turn in contract.ACTIONS:
        upgrade.execute_control(driver, vision, directory, name, control, turn)
        if name in contract.CHECKPOINTS or name in ("select-built-design", "cancel-default"):
            park_pointer(driver)
        path = directory / f"{name}.png"
        state = upgrade.observe(driver, path, name, vision, turn)
        if name in ("select-built-design", "cancel-default"):
            baseline = path
        if name not in contract.CHECKPOINTS:
            continue
        if baseline is None:
            raise ProtocolError("Original Workshop quote is missing its pre-dialog frame")
        unit, = [row for row in state["world"]["units"] if row["prototype_id"] == upgrade.contract.OLD_SLOT]
        if (unit["runtime_id"], unit["owner"], unit["home_base_id"], state["energy"]["1"]) != (7, 1, 0, 114):
            raise ProtocolError("Original Workshop quote missing the built unit or energy fixture")
        with vision.Image.open(path) as frame, vision.Image.open(baseline) as before:
            locations = locate(frame.convert("RGB"), before.convert("RGB"), state["render"], vision.vision)
        checkpoints.append({"checkpoint": name, "quote": state["render"], "locations": locations})
        (directory / "locations-progress.json").write_text(json.dumps(checkpoints, indent=2) + "\n")
    output = {"checkpoints": checkpoints}
    contract.validate_output(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        contract.validate_case(case)
    initial_fingerprint = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="quote-locations-", dir=args.artifacts))
    print(f"Original Workshop quote location artifacts: {root}", file=sys.stderr, flush=True)
    startup = upgrade.production.creation.stock.startup
    observer = startup.base.FactionVision()
    vision = startup.transport.base.ContextVision()
    driver = None
    try:
        driver = startup.transport.base.ContextDriver(args.assets, args.wine, root)
        source = upgrade.prepare_source(driver)
        maps = driver.work / "game/maps"
        for path in maps.glob("*"):
            if path.is_file() and path.suffix.lower() == ".mp":
                path.unlink()
        terrain = startup.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        rows = []
        for case in cases:
            directory = root / case["id"]
            directory.mkdir()
            rows.append({"id": case["id"], "status": "ok", "output": capture(driver, observer, vision, directory)})
        if fingerprint() != initial_fingerprint:
            raise ProtocolError("Original Workshop quote location recorder changed during recording")
        write_response(dict(
            driver.metadata,
            contract=contract.ALGORITHM,
            adapter_sha256=initial_fingerprint,
            map_sha256=hashlib.sha256(terrain).hexdigest(),
            fixture=contract.FIXTURE,
            gaian_source=source,
            ocr_version=vision.vision.version,
            ocr_model_sha256=vision.vision.model_sha256,
        ), rows)
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop quote locations failed: {error}", file=sys.stderr)
        raise SystemExit(1)
