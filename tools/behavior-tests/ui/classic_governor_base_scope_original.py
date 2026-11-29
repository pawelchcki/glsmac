#!/usr/bin/env python3
"""Measure original Classic Advanced Settings for one selected base and Select All."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_advanced_governor_original as prior


base, operations, governor = prior.base, prior.operations, prior.governor
hq, layout, editor = base.hq, operations.layout, base.edit.editor
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-governor-base-scope.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-advanced-governor.json"
NAMES = (base.create.COLONY, "TEST GROVE")
PROJECT_COST = {"FORMERS": 20, "SCOUT PATROL": 10, "COLONY POD": 30}


def fingerprint():
    digest = hashlib.sha256(prior.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def settings(image, ocr, name, active):
    title = hq.text(image, ocr, (351, 139, 672, 164), {editor.BLUE}, f"GOVERNOR SETTINGS FOR {name}")
    rows = []
    for index, label in enumerate(prior.OPTION_LABELS):
        y = 173 + 22 * index
        marker = (183, y, 204, y + 20)
        checked = image.getpixel((795, y + 8)) in editor.SELECTED
        glyph = base.edit.LIGHT in set(image.crop(marker).getdata())
        if checked != glyph or checked != (active if index == 0 else 3 <= index <= 17):
            raise base.vision.VisionError(f"Classic two-city Settings checkbox differs at {label}")
        left = 209 if index < 5 else 225
        rows.append({
            "text": hq.text(image, ocr, (left, y + 2, 835, y + 20), {base.edit.BLACK}, label,
                            prior.OCR_ALTERNATES.get(index)),
            "checked": checked,
            "checkbox": hq.bounds(image, marker, base.edit.CHECK if checked else base.edit.DARK_CHECK),
            "bounds": hq.bounds(image, (205, y, 842, y + 21), editor.SELECTED if checked else editor.NORMAL),
        })
    return {
        "title": title,
        "title_frame": hq.bounds(image, (174, 136, 848, 166), {editor.OUTLINE}),
        "options_frame": hq.bounds(image, (177, 168, 843, 595), {editor.OUTLINE}),
        "options": rows,
        "buttons": {
            "ok": editor.button(image, ocr, (180, 603, 510, 631), (320, 607, 370, 626), "OK"),
            "cancel": editor.button(image, ocr, (512, 603, 842, 631), (627, 607, 719, 626), "CANCEL"),
        },
    }


def project_glyph(image, ocr, area, palette, desired):
    if isinstance(desired, str):
        return hq.text(image, ocr, area, palette, desired,
                       alternate="COLONY POX" if desired == "COLONY POD" else None)
    label, bounds = hq.lab.text_from_palette(image, ocr, area, palette, (3, 4, 5))
    if label == "COLONY POX":
        label = "COLONY POD"
    if label not in desired:
        raise base.vision.VisionError(f"Classic two-city Governor project outside the declared readbacks: {label!r}")
    return {"label": label, "bounds": bounds}


def report(image, ocr, step):
    modal = step["view"] == "settings"
    if image.getpixel((206, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Classic two-city Base Operations is not on Production")
    if operations.BLUE in set(image.crop((237, 144, 387, 500)).getdata()) and not modal:
        raise base.vision.VisionError("Classic two-city report contains an extra row")
    rows, mineral_stocks, production = [], [], []
    for index, name in enumerate(NAMES):
        dy = 42 * index
        top = 58 + dy
        outline = (192, top, 831, top + 3)
        selected = layout.SELECTED_GREEN in set(image.crop(outline).getdata())
        if selected != (index in step["selected"]):
            raise base.vision.VisionError(f"Classic Governor row selection differs at {name}")
        color = layout.SELECTED_GREEN if selected else layout.ROW_EDGE
        row = {
            "city": hq.text(image, ocr, (236, 61 + dy, 402, 77 + dy), {operations.BLUE}, name),
            "selected": selected,
        }
        desired = step["projects"][index]
        variable = isinstance(desired, list)
        project = project_glyph(image, ocr, (487, 68 + dy, 575, min(126, 89 + dy)),
                                {operations.GREEN, layout.TEXT_GOLD}, desired)
        row["project"] = {"unit_visible": True} if variable else project
        details = {"glyph": project}
        if modal:
            row["selection_edge"] = hq.bounds(image, outline, {color})
        else:
            row["bounds"] = hq.bounds(image, (190, 56 + dy, 835, 101 + dy), {color})
            row["city_icon"] = base.spatial.measure_bounds(image, (194, 62 + dy, 231, 96 + dy),
                                                           lambda pixel: pixel not in layout.ROW_BACKGROUND)
            details["icon"] = base.spatial.measure_bounds(image, (437, 64 + dy, 487, 96 + dy),
                                                           lambda pixel: pixel not in layout.ROW_BACKGROUND)
            status_area = (235, 82 + dy, 385, 98 + dy)
            off = operations.BLUE in set(image.crop(status_area).getdata())
            if off != (index in step["off"]):
                raise base.vision.VisionError(f"Classic Governor Off report differs at {name}")
            row["governor_active"] = not off
            if off:
                row["status"] = hq.text(image, ocr, status_area, {operations.BLUE}, "GOVERNOR OFF")
            stock, bounds = hq.lab.text_from_palette(image, ocr, (703, 68 + dy, 772, 90 + dy),
                                                      {layout.TEXT_GREEN}, (3, 4, 5))
            ratio = re.fullmatch(r"\((\d+)/(\d+)\)", stock)
            if not ratio or int(ratio[2]) != PROJECT_COST[project["label"]]:
                raise base.vision.VisionError(f"Classic two-city report stock differs for {name}: {stock!r}")
            details["cost"] = int(ratio[2])
            if not variable:
                row.update(project_cost=details["cost"], project_icon=details["icon"])
            mineral_stocks.append({"amount": int(ratio[1]), "bounds": bounds})
        production.append(details)
        rows.append(row)
    footer, reserves = operations.campaign_footer(image, ocr)
    paint = {"title": hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS"),
             "rows": rows, "campaign_footer": footer}
    if modal:
        paint["settings"] = settings(image, ocr, NAMES[step["settings_city"]], step["active"])
    else:
        paint["controls"] = [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS]
        paint["panes"] = {name: hq.bounds(image, region, {color}) for name, (region, color) in layout.PANES.items()}
        paint["governor"] = operations.lower_tabs(image, ocr, "governor")
    return {"paint": paint, "private": {"reserves": reserves["amount"], "stock": mineral_stocks,
                                        "production": production}}


def city(image, ocr, step):
    if image.getpixel((321, 306)) not in base.city.city.SELECTED_TAB:
        raise base.vision.VisionError("Classic two-city Governor readback Resource is not selected")
    name = NAMES[step["city"]]
    population_area = (460, 145, 482, 169)
    if base.POPULATION_GREEN in set(image.crop(population_area).getdata()):
        digit = base.population_badge(image, ocr, population_area, 1)["digit"]
    else:
        digit = hq.text(image, ocr, population_area, {layout.TEXT_GREEN}, "1", scales=(4, 5, 6))
    desired = step["project"]
    variable = isinstance(desired, list)
    if variable:
        project = project_glyph(image, ocr, (20, 640, 128, 657), {(53, 61, 115)}, desired)
    else:
        project = base.city.glyph(image, ocr, (20, 640, 128, 657), (53, 61, 115), desired)
    paint = {
        "base": base.city.glyph(image, ocr, (390, 585, 640, 618), base.city.city.TITLE, name),
        "year": base.city_year(image, ocr),
        "governor": governor.strip(image, ocr, step["active"], None),
        "project": {"unit_visible": True} if variable else project,
        "population": {"amount": int(digit["label"]), "digit": digit},
        "inhabitants": base.citizen_portraits(image, 1),
        "city_arrows": {
            "previous": hq.bounds(image, (265, 580, 292, 620), editor.NORMAL),
            "next": hq.bounds(image, (733, 580, 759, 620), editor.NORMAL),
        },
        "ok": editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
    }
    raw = base.city_production_readback(image, ocr)
    raw["project"] = project
    raw["reserves"] = base.home.city_guards(image, ocr)["city_reserves"]
    return {"paint": paint, "private": raw}


def selected_site(image, ocr):
    tile = base.create.tile_view(image, ocr)
    height = base.pixels.text(image, (143, 618, 238, 637), base.hud.GREEN_TEXT, ocr, compact=True)
    if height.startswith("ELEV:"):
        feature_area = (143, 650, 237, 667)
        feature_ink = base.hud.GREEN_TEXT in set(image.crop(feature_area).getdata())
        feature = base.pixels.text(image, feature_area, base.hud.GREEN_TEXT, ocr, compact=True) if feature_ink else ""
        surface = "fungus" if "FUNG" in feature else "land"
    elif height.startswith(("OCEANSHELF", "OCEAN", "DEEP")):
        surface = "ocean"
    else:
        raise base.vision.VisionError(f"Classic founding plot has unreadable terrain: {height!r}")
    return {"tile": tile, "surface": surface, "height": height}


def execute(driver, actions):
    for action in actions:
        if isinstance(action, dict):
            subprocess.run(["xdotool", "type", "--clearmodifiers", action["type"]], env=driver.env,
                           check=True, timeout=10)
        else:
            base.moves.execute(driver, [action])


def find_plot(driver, ocr, folder, origin, choices):
    execute(driver, ["v"])
    for index, (outbound, inbound, dx, dy) in enumerate(choices):
        target = [(origin[0] + dx) % 80, origin[1] + dy]
        if not 0 <= target[1] < 80:
            continue
        execute(driver, outbound)
        location = base.landing.settled(driver, ocr, folder / f"site-{index}.png",
                                        lambda image: selected_site(image, ocr))
        if location["tile"]["coordinates"] != target:
            raise ProtocolError("Classic two-city map selected an unexpected original tile")
        if location["surface"] == "land":
            return {"terrain": "land", "steps_from_capital": 2}, {"attempt": index, **location}
        execute(driver, inbound)
    raise ProtocolError("Classic two-city scope found no dry plot two moves away")


def pod_sprite(image):
    flag = hq.bounds(image, (0, 0, 1024, 510), {(0, 255, 0)})
    x, y, right, bottom = flag
    if (right - x, bottom - y) != (2, 21):
        raise base.vision.VisionError("Classic original plot lacks exactly one Gaian unit flag")
    steel = {(64, 76, 76), (72, 88, 88), (80, 104, 104), (100, 124, 124), (163, 188, 185)}
    body = hq.bounds(image, (x + 3, y + 11, min(x + 66, 1024), min(y + 58, 510)), steel)
    left, top, right, bottom = body
    if not (28 <= right - left <= 64 and 21 <= bottom - top <= 46):
        raise base.vision.VisionError("Classic original Colony Pod body is ambiguous")
    return {"flag": flag, "body": body, "click": [(left + right) // 2, (top + bottom) // 2]}


def name_dialog(image, ocr, step):
    paint = {
        "frame": base.pixels.outer_frame(image, (249, 252, 775, 555)),
        "title": editor.label(image, ocr, (264, 257, 762, 283), "ENTER A NAME FOR YOUR NEW BASE."),
        "field": hq.bounds(image, (264, 289, 759, 326), {editor.OUTLINE}),
        "prompt": editor.label(image, ocr, (273, 289, 321, 316), "NAME:", (120, 164, 212)),
        "buttons": {
            "ok": editor.button(image, ocr, (268, 331, 511, 358), (372, 335, 405, 353), "OK"),
            "cancel": editor.button(image, ocr, (511, 331, 755, 358), (584, 335, 680, 353), "CANCEL"),
        },
    }
    if step["selected"]:
        selection = hq.bounds(image, (320, 288, 752, 322), {(100, 81, 63)})
        name, glyphs = hq.lab.text_from_palette(image, ocr, selection, {base.edit.BLACK}, (3, 4, 5))
        if not any(character.isalpha() for character in name):
            raise base.vision.VisionError(f"Original generated base name is unreadable: {name!r}")
        paint["initial_name"] = {"selected": True, "present": bool(name), "selection_origin": selection[:2]}
        return {"paint": paint, "private": {"generated_name": name, "selection": selection, "glyphs": glyphs}}
    # Measure the typed glyphs inside the original field; the caret blinks at their right edge.
    paint["name"] = hq.text(image, ocr, (322, 298, 398, 310), {(120, 164, 212)}, step["name"])
    return {"paint": paint}


def archive(image, ocr, name):
    face = hq.bounds(image, (820, 745, 1024, 768), {(136, 12, 12), (224, 44, 20)})
    glyph = editor.label(image, ocr, (886, 748, 963, 767), name, base.edit.BLACK)
    return {"button": {"glyph": glyph, "bounds": face}}


def observe(image, ocr, step):
    view = step["view"]
    if view in ("report", "settings"):
        return report(image, ocr, step)
    if view == "city-scope":
        return city(image, ocr, step)
    if view == "design":
        return {"paint": base.create.design_chooser(image, ocr, {"focus": "COLONY POD"})}
    if view == "pod-ready":
        paint = {
            "unit": hq.text(image, ocr, (28, 638, 124, 654), {base.hud.GREEN_TEXT}, "COLONY POD",
                            alternate="COLONY POX"),
            "home": base.landing.caption(image, ocr, base.pixels, (11, 668, 125, 682), NAMES[0], base.hud.GREEN_TEXT,
                                         compact=True),
            "moves": base.landing.caption(image, ocr, base.pixels, (10, 681, 121, 694), "MOVES:1", base.hud.GREEN_TEXT,
                                          compact=True),
            "editor": hq.text(image, ocr, (405, 521, 622, 541), {(232, 212, 140)}, "SCENARIO EDITOR DEACTIVATED."),
        }
        return {"paint": paint, "private": {**selected_site(image, ocr), "sprite": pod_sprite(image)}}
    if view == "name":
        return name_dialog(image, ocr, step)
    if view == "archive":
        return {"paint": archive(image, ocr, step["button"])}
    if view == "notice":
        return {"paint": {
            "frame": base.pixels.outer_frame(image, (149, 253, 874, 552)),
            "title": editor.label(image, ocr, (425, 257, 594, 283), "CHIEF LIBRARIAN"),
            "founding": editor.label(image, ocr, (383, 286, 647, 316), "TEST GROVE FOUNDED IN 2101."),
            "ok": editor.button(image, ocr, (177, 419, 845, 446), (490, 421, 529, 444), "OK"),
        }}
    return governor.observe(image, ocr, step)


def capture(driver, ocr, folder, config, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic two-city Governor differs from the frozen original landing")
    trace, private = [], {}
    for step in config["steps"]:
        identity, view = step["id"], step["view"]
        actions = [private["pod-ready-editor-off"]["sprite"]["click"] if action == {"click": "pod-sprite"}
                   else action for action in step["actions"]]
        execute(driver, actions)
        if view == "find-plot":
            paint, raw = find_plot(driver, ocr, folder, private["stock-map"]["tile"]["coordinates"], config["plots"])
            point = {"size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "paint": paint}
        else:
            point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                         lambda image: observe(image, ocr, step))
            raw = point.pop("private", {})
        private[identity] = raw
        if view == "pod-ready" and raw["tile"] != private["build-site"]["tile"]:
            raise ProtocolError("Original Colony Pod ready on a different plot")
        if "reserves" in raw and "stock-map" in private:
            reserves = raw["reserves"]
            initial_reserves = private["stock-map"]["reserves"]["amount"]
            if (reserves["amount"] if isinstance(reserves, dict) else reserves) != initial_reserves:
                raise ProtocolError(f"Classic two-city Governor changed treasury at {identity}")
        trace.append({"id": identity, "view": view, **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    if trace[:3] != accepted["trace"][:3]:
        raise ProtocolError("Classic two-city Governor differs from the accepted stock city and map")
    starting_amounts = [row["amount"] for row in private["starting-report"]["stock"]]
    for step in config["steps"]:
        if step["view"] == "report":
            if [row["amount"] for row in private[step["id"]]["stock"]] != starting_amounts:
                raise ProtocolError(f"Classic two-city Governor changed mineral stock at {step['id']}")
    after_enable = private["both-on-applied"]["production"][1]["glyph"]["label"]
    for step in config["steps"]:
        details = private[step["id"]]
        if "projects" in step and isinstance(step["projects"][1], list):
            seen = details["production"][1]["glyph"]["label"]
        elif step["view"] == "city-scope" and isinstance(step["project"], list):
            seen = details["project"]["label"]
        else:
            continue
        if seen != after_enable:
            raise ProtocolError(f"Classic Test Grove project changed after reopening at {step['id']}")
    (folder / "private-readbacks.json").write_text(json.dumps(private, indent=2) + "\n")
    return {"prefix": prefix, "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "trace": trace,
            "preserved": {"treasury": True, "post_founding_mineral_stocks": True,
                          "test_grove_project_after_bulk_enable": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic two-city Governor case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(PREFIX), read_json(prior.CASES))[config["settings_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-governor-base-scope-", dir=args.artifacts))
    print(f"Private original two-city Governor frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        result = capture(driver, ocr, folder, config, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic two-city Governor recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
