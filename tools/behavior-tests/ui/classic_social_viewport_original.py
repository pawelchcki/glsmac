#!/usr/bin/env python3
"""Measure the original Classic Social Engineering UI on a physical 800×600 display."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_conquer_save_resume_original as saved
from ui import classic_map_viewport_original as original_map
from ui import classic_menu_viewport_original as viewport
from ui import classic_social_locations_original as social
from ui import classic_to_crossfire_load_original as source_save
from ui import classic_workshop_locations_original as controls
from ui import classic_workshop_viewport_original as settling


CASES = Path(__file__).with_name("cases") / "classic-social-viewport.json"
RATINGS = ("0", "0", "0", "+2", "+1", "0", "0", "0", "-1", "0")


def policy_locations(image, ocr):
    policies = social.policies(settling.BodyFrame(image), ocr)
    # The upstream reader measures the pixels in its original search grid.
    for policy in policies:
        policy["frame"] = list(settling.viewport_box(policy["frame"]))
        heading = policy["heading"]
        heading["bounds"] = list(settling.viewport_box(heading["bounds"]))
        for cell in policy["cells"]:
            cell["option_bounds"] = list(settling.viewport_box(cell["option_bounds"]))
            cell["modifier_frame"] = list(settling.viewport_box(cell["modifier_frame"]))
            option = cell["selected_option"]
            if option:
                option["selected"] = True
                for key in ("bounds", "plate_bounds"):
                    option[key] = list(settling.viewport_box(option[key]))
    return policies


def rating_locations(image, ocr):
    entries = []
    for index, ((label, _), value) in enumerate(zip(social.RATINGS, RATINGS, strict=True)):
        top = 61 + 22 * index
        entries.append({
            "label": social.glyph(image, ocr, (661, top + 2, 743, top + 20), social.DARK, label),
            "value": social.glyph(image, ocr, (746, top + 2, 770, top + 20), social.DARK, value),
            "icon": social.bounds(image, (632, top + 1, 660, top + 21), social.ICON),
            "plate": social.bounds(image, (625, top, 772, top + 23), controls.spatial.CONTROL_FILL),
        })
    return {
        "heading": social.glyph(image, ocr, (648, 41, 755, 59), social.TEAL, "SOCIETY"),
        "frame": social.bounds(image, (622, 36, 773, 284), social.FRAME),
        "ratings": entries,
    }


def read_allocations(image, ocr):
    allocations = {}
    for index, (name, x) in enumerate(zip(social.ALLOCATIONS, (14, 190, 366), strict=True)):
        area = (x + 27, 541, x + 157, 562)
        caption = social.pixels.text(image, area, social.TEAL, ocr)
        match = re.fullmatch(rf"{name} (\d+)%", caption)
        if not match:
            raise controls.vision.VisionError(f"Original Classic allocation label reads {caption!r}")
        percent = int(match[1])
        lock_area = (x, 569, x + 24, 587)
        locked = any(color in social.LOCK_CHECKED for color in image.crop(lock_area).getdata())
        track_area = (x + 22, 569, x + 170, 587)
        allocations[name.lower()] = {
            "caption": {"label": caption, "bounds": social.bounds(image, area, {social.TEAL})},
            "percent": percent,
            "decrease": social.bounds(image, (x, 539, x + 20, 563), social.ARROW),
            "increase": social.bounds(image, (x + 147, 539, x + 166, 563), social.ARROW),
            "lock": social.bounds(image, lock_area, social.LOCK_CHECKED if locked else social.LOCK_IDLE),
            "locked": locked,
            "bar_track": social.bounds(image, track_area, social.TRACK[index] | social.FILL[index]),
            "bar_fill": social.bounds(image, track_area, social.FILL[index]) if percent else None,
        }
    return allocations


def lower_panel(image, ocr):
    return {
        "panes": [social.bounds(image, area, social.FRAME) for area in
                  ((3, 396, 246, 534), (255, 396, 546, 519), (552, 397, 799, 594))],
        "heading": social.glyph(image, ocr, (306, 413, 496, 435), (168, 212, 220), "SOCIAL ENGINEERING"),
        "effect_heading": social.glyph(image, ocr, (596, 407, 756, 429), social.TEAL, "SOCIAL EFFECTS"),
        "budget_labels": [
            {"label": title, "bounds": social.bounds(image, area, {social.BODY})}
            for title, area in (("NET INCOME", (266, 449, 531, 466)),
                                ("BREAKTHROUGHS", (266, 466, 531, 482)))
        ],
        "effect_lines": social.bands(image, (559, 438, 793, 587), {social.BODY}),
    }


def read_tour(image, ocr):
    reader = controls.Painter(image, ocr)
    reader.panel("tour", "Social Engineering guided tour", (6, 391, 442, 588))
    reader.add("tour-message", "text", "Visible tour message", (23, 412, 425, 552),
               controls.TOUR_INK, "glyph-pixels", "tour")
    for key, label, face, glyph in (
        ("tour-start", "TOUR", (22, 557, 224, 578), (98, 559, 146, 576)),
        ("tour-continue", "CONTINUE", (224, 557, 426, 578), (292, 559, 357, 576)),
    ):
        reader.add(key, "button", label, face, controls.BUTTON, "painted-control", "tour")
        reader.glyph(f"{key}-label", label, glyph, social.DARK, key, verify=True)
    return reader.elements


def read_social(image, ocr, spec):
    footer = [
        social.button(image, ocr, face, glyph, label)
        for label, face, glyph in (
            ("OK", (149, 345, 318, 373), (214, 348, 257, 368)),
            ("RESET", (318, 345, 482, 373), (366, 348, 433, 368)),
            ("CANCEL", (482, 345, 645, 373), (529, 348, 604, 368)),
        )
    ]
    result = {"panel_frame": social.bounds(image, (18, 33, 781, 337), {(73, 108, 61)}),
              "footer": footer}
    if spec["view"] == "tour":
        result["elements"] = read_tour(image, ocr)
        return result
    allocations = read_allocations(image, ocr)
    observed = [control["percent"] for control in allocations.values()]
    if observed != spec["rates"] or allocations["labs"]["locked"] != spec["labs_lock"]:
        raise controls.vision.VisionError(f"Original Classic allocation is {observed} with labs state "
                                        f"{allocations['labs']['locked']}")
    result.update(policies=policy_locations(image, ocr), society=rating_locations(image, ocr),
                  allocations=allocations, lower_panel=lower_panel(image, ocr))
    return result


def capture(args, folder, spec):
    origin, target = folder / "source", folder / "social"
    origin.mkdir()
    target.mkdir()
    ocr = controls.vision.MenuVision()
    try:
        source, source_trace, source_count, source_meta = source_save.source_capture(args, ocr, origin, spec)
        driver = viewport.classic_800(args.assets, args.wine, target)
        try:
            filename = original_map.FILE
            copy = driver.executable.parent / "saves" / filename
            if copy.exists():
                raise ProtocolError("Unexpected existing Classic target Save")
            copy.parent.mkdir(exist_ok=True)
            shutil.copyfile(source, copy)
            viewport.start(driver)
            centers = viewport.classic.MAIN_CENTERS
            viewport.settled(driver, ocr, target / "title.png", centers, "START GAME", 0)
            for _ in range(3):
                driver.key("ArrowDown")
                time.sleep(.15)
            viewport.settled(driver, ocr, target / "load-focused.png", centers, "START GAME", 3)
            driver.key("Enter")
            settling.settle(driver, ocr, target / "load-selected.png",
                            lambda image: original_map.read_selector(image, ocr))

            trace = []
            original_world = canonical(source_trace[-1]["world"])
            for step in spec["steps"]:
                identity, view = step["id"], step["view"]
                saved.press(driver, [step["action"]], filename)

                def read(image):
                    if identity == "map-loaded":
                        return original_map.read_hud(image, ocr, False, False)
                    if view == "map":
                        return settling.read_map(image, ocr, 2169)
                    return read_social(image, ocr, step)

                locations = settling.settle(driver, ocr, target / f"{identity}.png", read)
                world = saved.scenario.state(driver)
                if canonical(world) != original_world:
                    raise ProtocolError(f"Original Classic allocation route changed recorded actors at {identity}")
                trace.append({"id": identity, "locations": locations, "world": world})
            if copy.read_bytes() != source.read_bytes():
                raise ProtocolError("Classic allocation route changed the private source save copy")
            meta = dict(driver.metadata, ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
            return meta, {"space": controls.spatial.VIEWPORT_SPACE, "size": list(viewport.SIZE),
                          "source": {"case": spec["source_case"], "sha256": source_meta["executable_sha256"],
                                     "launch_checkpoints": source_count, "save_checkpoints": len(source_trace)},
                          "trace": trace}
        finally:
            driver.close()
    finally:
        ocr.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic Social Engineering case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-social-800-", dir=args.artifacts))
    metadata, result = capture(args, folder, case["input"])
    modules = (social, controls, original_map, source_save, viewport, settling, saved)
    inputs = (Path(__file__), CASES, *(Path(module.__file__) for module in modules))
    digest = sha256(b"".join(path.read_bytes() for path in inputs)).hexdigest()
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=digest),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
