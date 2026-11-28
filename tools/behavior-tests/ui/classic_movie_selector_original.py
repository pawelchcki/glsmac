#!/usr/bin/env python3
"""Measure the actual classical Scenario Editor movie selector and its cancel route."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import classic_scenario_editor_original as editor
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-movie-selector.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
BLACK = (0, 0, 0)
SCROLL_FACE = {(53, 61, 115), (17, 50, 79)}
TRACK = {(11, 18, 24), *SCROLL_FACE}
NAMES = (
    "CLINICAL IMMORTALITY", "THE ASCENT TO TRANSCENDENCE", "THE ASCETIC VIRTUES", "THE BULK MATTER TRANSMITTER",
    "THE CITIZENS' DEFENSE FORCE", "THE CLONING VATS", "THE COMMAND NEXUS", "THE CYBORG FACTORY",
    "THE DREAM TWISTER", "THE EMPATH GUILD", "THE HUMAN GENOME PROJECT", "THE HUNTER-SEEKER ALGORITHM",
    "THE LIVING REFINERY", "THE LONGEVITY VACCINE", "THE MARITIME CONTROL CENTER", "THE MERCHANT EXCHANGE",
    "THE NANO FACTORY", "THE NETWORK BACKBONE", "THE NEURAL AMPLIFIER", "THE PHOLUS MUTAGEN", "THE PLANETARY DATALINKS",
    "THE PLANETARY TRANSIT SYSTEM", "THE SELF-AWARE COLONY", "THE SINGULARITY INDUCTOR", "THE SPACE ELEVATOR",
    "THE SUPERCOLLIDER", "THE TELEPATHIC MATRIX", "THE THEORY OF EVERYTHING", "THE UNIVERSAL TRANSLATOR",
    "THE VIRTUAL WORLD", "THE VOICE OF PLANET", "THE WEATHER PARADIGM", "THE XENOEMPATHY DOME",
)
PAGES = (NAMES[:12], NAMES[11:23], NAMES[22:], NAMES[-1:])


def fingerprint():
    digest = hashlib.sha256(hq.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX, Path(editor.__file__), Path(editor.classic_menus.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def picker_rows(image, ocr, page, focus):
    rows = []
    for index in range(12):
        top = 248 + 19 * index
        sample = image.getpixel((821, top + 6))
        if sample not in spatial.CONTROL_FILL:
            continue
        selected = sample in editor.SELECTED
        label, glyph = hq.lab.text_from_palette(image, ocr, (185, top + 1, 710, top + 15), {BLACK}, (3, 4, 5))
        label = label.replace("’", "'")
        if label == "THE WEATHER PARADIQM":
            label = "THE WEATHER PARADIGM"
        color = editor.SELECTED if selected else editor.NORMAL
        rows.append({"label": label, "selected": selected, "glyph_bounds": glyph,
                     "bounds": hq.bounds(image, (180, top, 844, top + 16), color)})
    if tuple(row["label"] for row in rows) != PAGES[page]:
        raise vision.VisionError("Classic Movie selector visible rows differ")
    if [row["label"] for row in rows if row["selected"]] != ([focus] if focus else []):
        raise vision.VisionError("Classic Movie selector visible focus differs")
    return rows


def picker(image, ocr, page, focus):
    return {
        "frame": pixels.outer_frame(image, (160, 208, 860, 550)),
        "title": editor.label(image, ocr, (377, 215, 644, 236), "SELECT SECRET PROJECT MOVIE"),
        "title_frame": hq.bounds(image, (174, 213, 851, 239), {editor.OUTLINE}),
        "list_frame": hq.bounds(image, (178, 245, 846, 477), {editor.OUTLINE}),
        "rows": picker_rows(image, ocr, page, focus),
        "scrollbar": {
            "frame": hq.bounds(image, (863, 226, 894, 479), {(28, 80, 99)}),
            "up": hq.bounds(image, (868, 234, 887, 252), SCROLL_FACE),
            "track": hq.bounds(image, (868, 258, 889, 452), TRACK),
            "thumb": hq.bounds(image, (868, 256, 889, 451), SCROLL_FACE),
            "down": hq.bounds(image, (868, 453, 887, 472), SCROLL_FACE),
        },
        "buttons": {
            "ok": editor.button(image, ocr, (179, 486, 510, 510), (324, 491, 363, 507), "OK"),
            "cancel": editor.button(image, ocr, (513, 486, 843, 510), (641, 491, 716, 507), "CANCEL"),
        },
    }


def map_status(image, ocr, *, tile_visible=True):
    reserves_label, reserves = hq.map_reserves(image, ocr)
    status = {
        "year": landing.caption(image, ocr, pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                hud.TEAL_TEXT, compact=True),
        "energy": reserves_label,
        "scout": landing.caption(image, ocr, pixels, (32, 637, 118, 655), "SCOUT PATROL",
                                 hud.GREEN_TEXT, compact=True),
        "order": landing.caption(image, ocr, pixels, (10, 708, 131, 724), "NO ORDERS", hud.GREEN_TEXT, compact=True),
        "menu": {
            "bounds": hud.button_face(image, (0, 521, 130, 555), (20, 539), hud.HUD_BUTTON),
            "label": landing.caption(image, ocr, pixels, (20, 529, 108, 549), "MENU", hud.ORANGE_TEXT),
        },
    }
    private = {"reserves": reserves}
    if tile_visible:
        private["tile_label_sha256"] = hashlib.sha256(image.crop((143, 620, 239, 696)).tobytes()).hexdigest()
    return status, private


def read_view(image, ocr, menu_ocr, step):
    view = step["view"]
    active = step.get("active", False) or view == "picker"
    if view == "picker":
        paint = {
            "menu": editor.classic_menus.menu_projection(image, menu_ocr, None),
            "selector": picker(image, ocr, step["page"], step.get("focus")),
            "editor": editor.editor_hud(image, ocr, 0, "ROUND"),
        }
    elif view == "editor-map":
        if menus.observe(image, menu_ocr)["headers"]:
            raise vision.VisionError("Classic editor map keeps an open menu")
        paint = {"editor": editor.editor_hud(image, ocr, 0, "ROUND")}
    else:
        observe = {key: step[key] for key in ("view", "active", "choice") if key in step}
        if active and view != "scenario":
            observe.update(brush=0, topology="ROUND")
        paint = editor.read_frame(image, ocr, menu_ocr, observe)
    if view == "scenario":
        command, = [row for row in paint["menu"]["child"]["rows"] if row.get("label") == "VIEW MOVIES..."]
        if command["tone"] != ("light" if active else "dark"):
            raise vision.VisionError("Classic Scenario Editor movie availability differs")
        if active:
            command["shortcut"] = editor.label(image, ocr, command["right_glyph_bounds"], "SHIFT+F8", (176, 212, 235))
    if active:
        paint["map"], private = map_status(image, ocr, tile_visible=view != "scenario")
        return {"paint": paint, "private": private}
    return {"paint": paint}


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(expected_prefix):
        raise ProtocolError("Classic movie-selector route differs from the accepted landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        _, opening = map_status(file.convert("RGB"), ocr)
    trace, private = [], {}
    for step in config["steps"]:
        driver.click(*step["click"])
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: read_view(image, ocr, menu_ocr, step))
        if "private" in point:
            private[step["id"]] = point.pop("private")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-map-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    if any(value != opening[field] for values in private.values() for field, value in values.items()):
        raise ProtocolError("Classic movie-selector route changed visible energy or tile labels")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
            "preserved": {"treasury": True, "tile_labels": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic movie selector case")
    case, = request["cases"]
    config = case["input"]
    expected_prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[config["landing_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-movies-", dir=args.artifacts))
    print(f"Private original movie selector frames: {folder}", file=sys.stderr, flush=True)
    ocr, menu_ocr = vision.MenuVision(), menus.glyphs.IngameMenuVision()
    try:
        driver = landing.classic.ClassicDriver(args.assets, args.wine, folder)
        try:
            result = capture(driver, ocr, menu_ocr, folder, config, expected_prefix)
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
        menu_ocr.close()
    if initial != fingerprint():
        raise ProtocolError("Classic movie selector recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
