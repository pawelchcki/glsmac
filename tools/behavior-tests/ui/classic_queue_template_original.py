#!/usr/bin/env python3
"""Trace the original Classic production queue template operating across two cities."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_governor_base_scope_original as scope


base, hq, editor = scope.base, scope.hq, scope.editor
city, picker = base.city.city, base.city.picker
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-queue-template.json"
FOUNDING = DIRECTORY / "observations/smac-gog-classic-governor-base-scope.json"
STOCK_TEMPLATE_NAMES = tuple(f"TEMPLATE {i}" for i in range(1, 9))
NAMES = scope.NAMES
BLACK = (0, 0, 0)
MENU_INK = (176, 212, 235)
FILLED_INK = (59, 111, 128)
EMPTY_INK = (36, 91, 110)
PICKER_BUTTONS = ("help", "ok", "replace", "insert", "delete", "cancel")


def fingerprint():
    digest = hashlib.sha256(scope.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, FOUNDING):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def execute(driver, actions):
    for action in actions:
        if action == "queue-context":
            subprocess.run(["xdotool", "mousemove", "182", "605", "click", "3", "mousemove", "10", "10"],
                           env=driver.env, check=True, timeout=10)
            time.sleep(0.35)
        else:
            scope.execute(driver, [action])


def read_queue(image, ocr, waiting, focus, partial=False):
    queue = {
        "pane_bounds": hq.bounds(image, (139, 570, 242, 711), {city.OUTLINE, city.INSET}),
        "button": {
            "bounds": hq.bounds(image, (140, 571, 240, 597), editor.NORMAL | editor.SELECTED),
            "glyph": hq.text(image, ocr, (151, 578, 226, 593), {BLACK}, "QUEUE"),
        },
    }
    if partial:
        if image.getpixel((150, 598)) not in editor.NORMAL:
            raise base.vision.VisionError("Classic template context does not select the first queue row")
        queue["visible_focus_bounds"] = hq.bounds(image, (144, 598, 183, 612), editor.NORMAL)
        return queue
    rows, actual_focus = [], None
    for index, top in enumerate(range(598, 710, 14)):
        color = image.getpixel((150, top))
        palette = editor.SELECTED if color in editor.SELECTED else editor.NORMAL if color in editor.NORMAL else None
        item = waiting[index] if index < len(waiting) else None
        expected = f"{index + 1}. {item or 'EMPTY SLOT'}"
        text_color = BLACK if palette else FILLED_INK if item else EMPTY_INK
        alternate = f"{index + 1}. FORMERE" if item == "FORMERS" else None
        label = hq.text(image, ocr, (148, top + 2, 232, top + 14), {text_color}, expected, alternate=alternate)
        row = {"slot": index + 1, "item": item, "label": label}
        if palette:
            if actual_focus is not None:
                raise base.vision.VisionError("Classic queue shows multiple focused rows")
            actual_focus = index + 1
            row["focus_bounds"] = hq.bounds(image, (143, top, 239, top + 14), palette)
            row["focus_style"] = "picker" if palette == editor.SELECTED else "context"
        rows.append(row)
    if actual_focus != focus:
        raise base.vision.VisionError(f"Classic queue focus expected {focus}, observed {actual_focus}")
    return {**queue, "waiting": waiting, "rows": rows, "focused_slot": actual_focus}


def context_menu(image, ocr, step):
    if step["view"] == "queue-context":
        entries = ["SELECT"]
        if step["occupied"]:
            entries.append("DELETE")
        entries.extend(("DELETE ALL ITEMS", "SAVE CURRENT LIST TO TEMPLATE.", "LOAD TEMPLATE INTO LIST."))
        right = 405
    else:
        entries = list(STOCK_TEMPLATE_NAMES)
        if step["named"]:
            entries[0] = "TWIN QUEUE"
        right = 288 if step["named"] else 284
    rows = []
    for index, label in enumerate(entries):
        top = 606 + 20 * index
        left = 183
        rows.append({
            "label": hq.text(image, ocr, (194, top + 2, right, min(768, top + 19)), {MENU_INK}, label),
            "bounds": hq.bounds(image, (left, top, right, min(768, top + 20)), editor.NORMAL),
        })
    return {"bounds": hq.bounds(image, (183, 606, right, min(768, 606 + 20 * len(entries))), editor.NORMAL),
            "rows": rows}


def template_name(image, ocr, typed):
    label_area = (299, 371, 430, 391)
    paint = {
        "frame_bounds": hq.bounds(image, (165, 322, 859, 442), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (424, 335, 612, 357), "NAME THIS TEMPLATE"),
        "field_bounds": hq.bounds(image, (176, 366, 847, 398), {editor.OUTLINE}),
        "prompt": editor.label(image, ocr, (181, 370, 298, 393), "TEMPLATE NAME:", (120, 164, 212)),
        "buttons": {
            "ok": editor.button(image, ocr, (178, 407, 510, 434), (329, 409, 362, 430), "OK"),
            "cancel": editor.button(image, ocr, (511, 407, 844, 434), (632, 409, 719, 430), "CANCEL"),
        },
    }
    if typed:
        paint["name"] = hq.text(image, ocr, (298, 375, 379, 386), {(120, 164, 212)}, "TWIN QUEUE")
    else:
        selection = hq.bounds(image, label_area, {(100, 81, 63)})
        paint["name"] = hq.text(image, ocr, selection, {BLACK}, "TEMPLATE 1")
        paint["selection_bounds"] = selection
    return paint


def overwrite(image, ocr, affirmative):
    prompt = {
        "frame_bounds": hq.bounds(image, (165, 302, 859, 463), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (415, 317, 610, 339), "OPERATIONS DIRECTOR"),
        "prompt": hq.text(image, ocr, (180, 345, 445, 367), {editor.BLUE},
                          'OVERWRITE "TWIN QUEUE" TEMPLATE?', alternate='OVERWRITE "TWIN QUEUE” TEMPLATE?'),
        "rows": [],
        "ok": editor.button(image, ocr, (178, 426, 844, 452), (493, 428, 528, 449), "OK"),
    }
    for index, label in enumerate(("NO", "YES")):
        y = 375 + 22 * index
        selected = image.getpixel((760, y + 8)) in editor.SELECTED
        if selected != (index == int(affirmative)):
            raise base.vision.VisionError("Classic overwrite confirmation focus differs")
        glyph = hq.bounds(image, (182, y + 3, 221, y + 20), {BLACK})
        prompt["rows"].append({
            "label": label, "glyph_bounds": glyph, "selected": selected,
            "bounds": hq.bounds(image, (180, y, 843, y + 22), editor.SELECTED if selected else editor.NORMAL),
        })
    return prompt


def production_picker(image, ocr, expected_focus, base_index):
    if base_index == 0:
        options = base.city.option_labels(image, ocr)
    else:
        labels = (*base.city.OPTIONS[:3], "(RELOCATE) HEADQUARTERS", *base.city.OPTIONS[3:])
        options = []
        for index, label in enumerate(labels):
            x = 175 + index % 5 * 135
            y = 68 + index // 5 * 108
            if index == 3:
                parts = [hq.text(image, ocr, (x + 2, y + top, x + 133, y + bottom), picker.TITLE_COLORS, expected)
                         for top, bottom, expected in ((5, 20, "(RELOCATE)"), (20, 33, "HEADQUARTERS"))]
                options.append({"id": "relocate-headquarters", "label": label, "headline": parts})
            else:
                alternate = "COLONY POX" if label == "COLONY POD" else None
                glyph = hq.text(image, ocr, (x + 2, y + 5, x + 133, y + 20), picker.TITLE_COLORS, label,
                                alternate=alternate)
                options.append({"id": glyph["label"].lower().removeprefix("the ").replace(" ", "-"),
                                "label": glyph["label"]})
    cards, focused = picker.painted_cards(image, options)
    if base_index == 1:
        relocate = cards[3]["option"]
        relocate["icon_bounds"] = base.spatial.measure_bounds(
            image, (588, 102, 706, 149), lambda color: color not in picker.CARD_BACKGROUND,
        )
    if focused != [expected_focus]:
        raise base.vision.VisionError("Classic template case production card focus differs")
    raw_details = []
    for card in cards:
        if card["option"] is not None:
            raw_details.append(card["option"].pop("detail_bounds"))
    buttons = {}
    for index, identity in enumerate(PICKER_BUTTONS):
        left = 201 + 103 * index
        bounds = hq.bounds(image, (left, 503, left + 103, 527), base.spatial.CONTROL_FILL)
        x1, y1, x2, y2 = bounds
        buttons[identity] = {
            "bounds": bounds,
            "glyph": hq.text(image, ocr, (x1 + 4, y1 + 3, x2 - 4, y2 - 3), {BLACK}, identity.upper()),
        }
    return {"cards": cards, "focus": focused[0], "buttons": buttons}, raw_details


def read_visual(image, ocr, step):
    view = step["view"]
    if view == "report":
        return scope.report(image, ocr, step)
    if view == "queue-city":
        observed = scope.city(image, ocr, step)
    else:
        partial_title = "(SAIA'S LANDING" if view == "queue-context" and step["city"] == 0 else None
        name = hq.text(image, ocr, (390, 585, 640, 618), {city.TITLE}, NAMES[step["city"]],
                       alternate=partial_title)
        active = hq.text(image, ocr, (20, 640, 128, 657), {(53, 61, 115)}, step["project"])
        observed = {"paint": {"base": name, "project": active}, "private": {}}
    partial = view in ("queue-context", "slots")
    observed["paint"]["queue"] = read_queue(image, ocr, step["waiting"], step.get("focus"), partial)
    if view == "queue-picker":
        observed["paint"]["picker"], observed["private"]["picker_forecast_bounds"] = production_picker(image, ocr, step["card"], step["city"])
    elif partial:
        observed["paint"]["menu"] = context_menu(image, ocr, step)
    elif view == "name":
        observed["paint"]["name_dialog"] = template_name(image, ocr, step["typed"])
    elif view == "overwrite":
        observed["paint"]["overwrite"] = overwrite(image, ocr, step["affirmative"])
    return observed


def capture_founding(driver, ocr, folder, config, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic queue template differs from the accepted original landing")
    history, private = [], {}
    for step in config["steps"][:12]:
        identity, view = step["id"], step["view"]
        actions = [private["pod-ready-editor-off"]["sprite"]["click"] if action == {"click": "pod-sprite"}
                   else action for action in step["actions"]]
        scope.execute(driver, actions)
        if view == "find-plot":
            paint, raw = scope.find_plot(driver, ocr, folder, private["stock-map"]["tile"]["coordinates"], config["plots"])
            point = {"size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "paint": paint}
        else:
            point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                        lambda image: scope.observe(image, ocr, step))
            raw = point.pop("private", {})
        if view == "pod-ready" and raw["tile"] != private["build-site"]["tile"]:
            raise ProtocolError("Classic queue template founding Pod differs from the measured tile")
        private[identity] = raw
        history.append({"id": identity, "view": view, **point})
        if history[-1] != accepted["trace"][len(history) - 1]:
            raise ProtocolError(f"Classic queue template differs from the accepted founding at {identity}")
    return prefix, history, private


def capture(driver, ocr, folder, config, founding_config, accepted):
    prefix, trace, founding = capture_founding(driver, ocr, folder, founding_config, accepted)
    raw_trace = {}
    treasury = founding["stock-map"]["reserves"]["amount"]
    for step in config["steps"]:
        execute(driver, step["actions"])
        identity = step["id"]
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                    lambda image: read_visual(image, ocr, step))
        raw = point.pop("private")
        raw_trace[identity] = raw
        if "reserves" in raw and raw["reserves"] != treasury:
            raise ProtocolError(f"Classic queue template changed Gaian treasury at {identity}")
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-readbacks.json").write_text(json.dumps({"founding": founding, "steps": raw_trace}, indent=2) + "\n")
    return {"prefix": prefix, "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "trace": trace,
            "preserved": {"treasury": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic two-city template case")
    case, = request["cases"]
    config = case["input"]
    scope_cases = read_json(scope.CASES)
    found_config, = (entry["input"] for entry in scope_cases["cases"] if entry["id"] == config["founding_prefix"])
    accepted = validate_observations(read_json(FOUNDING), scope_cases)[config["founding_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-queue-template-", dir=args.artifacts))
    print(f"Private original Classic queue template frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, folder, config, found_config, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic two-city queue template recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
