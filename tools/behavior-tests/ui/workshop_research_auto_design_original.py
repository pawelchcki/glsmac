#!/usr/bin/env python3
"""Observe original technology discoveries and their Workshop design consequences."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import re
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_opening_original as opening
from state_trace.ai_rival_attack_original import monuments_control
from ui import audio_visual_locations_original as audio
from ui import classic_preferences_gamma_original as preferences
from ui import production_picker_locations_original as production
from ui import spatial, workshop_geometry_original as geometry
from ui import workshop_obsolete_original as obsolete
from ui import workshop_trace_original as stock
from ui.faction_identity_original import opening_dialog
from ui.former_work_sources import block_rows
from ui.save_load_locations_original import bounds, element, union
from ui.vision import VisionError, consensus


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-research-auto-design.json"
START = stock.startup
NESTED = obsolete.SPECIAL.NESTED
BLACK = (0, 0, 0)
BLUE = (104, 140, 196)
TEAL = (60, 148, 124)
GREEN = (116, 156, 56)
SALMON = (218, 134, 119)
TITLE_GREEN = (88, 140, 44)
CARD_BLUE = (77, 156, 176)
MAP_MENU = (16, 526, 105, 551)
AUTO_DESIGN = "DESIGN UNITS AUTOMATICALLY."
AUTO_PRUNE = "AUTO-PRUNE OBSOLETE UNITS (RECOMMENDED)."
LIFECYCLE = (("Applied Physics", 3, "LASER (2)", SALMON),
             ("Doctrine: Mobility", 5, "SPEEDER (2)", TITLE_GREEN))


def research_bonus(raw, bonus):
    lines, rows = block_rows(raw, "GAIANS")
    index = rows[1]
    row = lines[index]
    fields = [field.strip() for field in row.split(",")]
    if fields[-2:] != ["FUNGNUTRIENT", "1"] or fields[:2] != ["TECH", "Ecology"] or "RESEARCH" in fields:
        raise ProtocolError("Original Gaian bonus row differs from the declared source")
    stripped = row.rstrip("\r\n")
    lines[index] = f"{stripped}, RESEARCH, {bonus}{row[len(stripped):]}"
    return "".join(lines).encode("latin1")


def install_fixture(driver, fixture):
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.casefold() == ".mp":
            path.unlink()
    terrain = START.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    path, = [entry for entry in (driver.work / "game").iterdir() if entry.name.casefold() == "gaians.txt"]
    source = path.read_bytes()
    modified = research_bonus(source, fixture["faction_research_bonus_per_base"])
    path.write_bytes(modified)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(), "gaian_source": {
        "original_sha256": hashlib.sha256(source).hexdigest(),
        "controlled_sha256": hashlib.sha256(modified).hexdigest(),
    }}


def setup(driver, observer, vision, directory, seed):
    driver.reset()
    choose = START.base.choose
    for index, name in enumerate(("START GAME", "LOAD MAP FILE")):
        choose(driver, observer, name, directory / f"wizard-menu-{index}.png", 45, startup=index == 0)

    def require(box, name, file):
        vision.wait(driver, lambda image: vision.require_text(image, box, name), directory / file, 45)

    require((365, 160, 676, 192), "LOAD", "wizard-load.png")
    vision.wait(driver, vision.map_choice, directory / "wizard-map-file.png", 45)
    driver.click(430, 225)
    driver.click(445, 521)
    choose(driver, observer, "CITIZEN", directory / "wizard-citizen.png", 45)
    choose(driver, observer, "CUSTOMIZE RULES", directory / "wizard-rules.png", 45)
    require((375, 514, 1005, 538), "BLIND RESEARCH", "wizard-directed.png")
    driver.click(362, 525)
    driver.click(679, 738)
    observer.wait(driver, directory / "wizard-roster.png", 45)
    driver.click(135, 88)
    driver.click(550, 147)
    driver.key("Enter")
    if observer.wait(driver, directory / "wizard-name.png", 45)["screen"] != "name":
        raise ProtocolError("Original Gaian name wizard did not settle")
    START.seed_control(driver, seed)
    driver.key("Enter")
    vision.wait(driver, lambda image: opening_dialog(observer, image), directory / "wizard-opening.png", 45)
    driver.key("Enter")
    require((260, 256, 765, 286), "FIRST BASE", "wizard-first-base.png")
    driver.key("Enter")
    require((40, 724, 220, 749), "TOUR", "wizard-tour.png")
    driver.click(365, 735)


def current_state(driver, screen):
    world = START.native(driver)
    if {player["id"]: player["faction_filename"] for player in world["players"] if player["alive"]} != opening.ROSTER:
        raise ProtocolError("The live original seven-player roster differs")
    city, = [base for base in world["bases"] if base["owner"] == 1]
    memory = START.NativeMemory(driver)
    try:
        open_ = bool(memory.image_word(stock.DESIGN_WINDOW + stock.WINDOW_STATE) & 1)
        modal = memory.image_word(stock.MODAL_STATE, signed=True)
        if open_ != (screen in ("workshop", "weapon")) or modal != (2 if screen == "weapon" else
                int(screen not in ("map", "city"))):
            raise VisionError(f"Live modal has not settled on {screen}: {(open_, modal)}")
        address = memory.address(production.anchors.BASES_ADDRESS + city["runtime_id"] * production.anchors.BASE_RECORD_BYTES)
        size, *fields = struct.unpack("<11i", memory.read(address + production.QUEUE_SIZE_OFFSET, 44))
        if not 0 <= size < len(fields) or fields[0] != city["project_id"]:
            raise VisionError("The original city queue has not settled")
        return {
            "world": world,
            "queue": {"current": fields[0], "waiting": fields[1:1 + size]},
            "prototypes": stock.read_prototypes(memory, 1),
            "draft": stock.read_draft(memory, 1) if open_ else None,
            "picker": obsolete.native_picker(memory, address) if screen == "production" else None,
        }
    finally:
        memory.close()


def glyph(image, ocr, identity, region, color, parent=None):
    mask = stock.label_mask(image, region, color, ocr)
    if mask is None:
        raise VisionError(f"No original ink for {identity}")
    readings = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS))
                for scale in (4, 5, 6)]
    normalized = [re.sub(r"['’]+", "'", label).replace("}", ")") for label in readings]
    try:
        label = consensus(normalized)
    except VisionError as error:
        raise VisionError(f"{identity}: {error}") from error
    return element(identity, "text", label, bounds(image, region, {color}), "glyph-pixels", parent)


def preferences_layout(image, ocr):
    reading = preferences.preferences(image, ocr, "basic")
    items = [element("preferences", "window", "Preferences", reading["frame"], "painted-frame")]
    for ordinal, (name, row) in enumerate(reading["controls"].items()):
        identity = f"preferences-button-{ordinal}"
        left, top, right, bottom = row["painted_bounds"]
        items.extend((
            element(identity, "button", name, row["painted_bounds"], "painted-control",
                    "preferences", selected=row["highlighted"]),
            glyph(image, ocr, f"{identity}-label", (left + 3, top + 2, right - 3, bottom - 2), BLACK, identity),
        ))
    for ordinal, row in enumerate(reading["rows"]):
        identity = f"preference-{ordinal}"
        items.extend((
            element(identity, "checkbox", row["label"], row["checkbox_bounds"], "checkbox-pixels", "preferences",
                    selected=row["checked"]),
            element(f"{identity}-label", "text", row["label"], row["label_bounds"], "glyph-pixels", "preferences"),
        ))
    labels = {item["label"] for item in items if item["role"] == "checkbox"}
    if not {AUTO_DESIGN, AUTO_PRUNE}.issubset(labels):
        raise VisionError("Original Preferences does not paint both Workshop controls")
    return items


def research_layout(image, ocr, variant):
    # The chooser's top and card height change with the available technology count.
    top, card_height, count = ((24, 345, 7) if variant == 0 else (176, 385, 4))
    frame = bounds(image, (37, top, 987, top + 31), NESTED.FRAME)
    headline = glyph(image, ocr, "research-caption", (390, top + 3, 640, top + 24), CARD_BLUE, "goals")
    if headline["label"] != "SELECT RESEARCH GOAL":
        raise VisionError("The original directed-research chooser is absent")
    items = [headline]
    for index in range(count):
        row, col = divmod(index, 4)
        x, y = 39 + 237 * col, top + 30 + card_height * row
        region = (x, y, x + 234, y + card_height - 3)
        identity = f"goal-{index}"
        title = glyph(image, ocr, f"{identity}-title", (x + 4, y + 3, x + 229, y + 27), TEAL, identity)
        frame_bounds = bounds(image, region, NESTED.FRAME)
        selected = image.getpixel((x + 5, y + 6)) in {(14, 34, 67), (27, 33, 31)}
        items.extend((element(identity, "option", title["label"], frame_bounds, "painted-frame", "goals",
                              selected=selected), title))
    if variant == 0:
        items.append(glyph(image, ocr, "laser-advance", (584, 667, 685, 686), (232, 212, 140), "goal-6"))
    return [element("goals", "panel", headline["label"], union([frame, *[row["bounds"] for row in items]]),
                    "painted-frame"), *items]


def breakthrough_layout(image, ocr, technology):
    name, _, advance, color = technology
    caption = glyph(image, ocr, "breakthrough-caption", (314, 100, 711, 123), BLUE, "breakthrough")
    title = glyph(image, ocr, "breakthrough-technology", (367, 129, 664, 174), color, "breakthrough")
    if caption["label"] != "OUR RESEARCHERS HAVE MADE A BREAKTHROUGH!" or title["label"] != name.upper():
        raise VisionError("Original breakthrough title differs from the actual goal")
    items = [
        element("breakthrough", "dialog", caption["label"],
                bounds(image, (240, 87, 785, 682), {(73, 108, 61)}), "painted-frame"),
        caption, title,
        element("technology-emblem", "image", title["label"], bounds(image, (406, 176, 616, 339), {color}),
                "painted-illustration-pixels", "breakthrough"),
    ]
    for identifier, area, heading in (
        ("base-facilities", (251, 344, 511, 445), (275, 346, 493, 366)),
        ("technologies", (512, 344, 773, 445), (541, 346, 740, 366)),
        ("unit-advances", (251, 446, 511, 548), (278, 447, 494, 468)),
        ("miscellaneous", (512, 446, 773, 548), (539, 447, 746, 468)),
    ):
        label = glyph(image, ocr, f"{identifier}-label", heading, BLUE, identifier)
        items.extend((element(identifier, "panel", label["label"], bounds(image, area, NESTED.FRAME),
                              "painted-frame", "breakthrough"), label))
    item = glyph(image, ocr, "unit-advance", (251, 471, 379, 491), BLUE, "unit-advances")
    if item["label"] != advance:
        raise VisionError(f"Original breakthrough painted an unexpected unit advance: {item['label']}")
    items.append(item)
    subordinate = {
        "Applied Physics": (("technologies", 372), ("technologies", 389), ("technologies", 406)),
        "Doctrine: Mobility": (("base-facilities", 372), ("technologies", 372), ("technologies", 389)),
    }
    for index, (parent, y) in enumerate(subordinate[name]):
        x = 251 if parent == "base-facilities" else 512
        items.append(glyph(image, ocr, f"related-item-{index}", (x, y - 2, x + 248, y + 14), BLUE, parent))
    for index, y in enumerate((550, 564, 578, 606, 620)):
        items.append(glyph(image, ocr, f"quotation-line-{index}", (251, y, 706, y + 15), GREEN, "breakthrough"))
    for name, region in (("quote-audio", (707, 600, 740, 638)), ("datalinks", (741, 600, 770, 638))):
        items.append(element(name, "button", None, bounds(image, region, {(53, 61, 115), (164, 176, 232)}),
                             "painted-control", "breakthrough"))
    button = glyph(image, ocr, "breakthrough-ok-label", (470, 649, 553, 669), BLACK, "breakthrough-ok")
    items.extend((element("breakthrough-ok", "button", button["label"],
                          bounds(image, (250, 647, 775, 674), spatial.CONTROL_FILL),
                          "painted-control", "breakthrough"), button))
    return items


def proposals_layout(image, ocr, selection):
    ink = (92, 124, 188)
    title = glyph(image, ocr, "proposal-title", (414, 260, 606, 280), ink, "proposal")
    if title["label"] != "OPERATIONS DIRECTOR":
        raise VisionError("Original automatic design proposal has not appeared")
    items = [
        element("proposal", "dialog", title["label"],
                bounds(image, (174, 254, 849, 548), {(49, 78, 44), (73, 108, 61)}), "painted-frame"),
        title,
        glyph(image, ocr, "proposal-message-1", (178, 291, 850, 310), ink, "proposal"),
        glyph(image, ocr, "proposal-message-2", (178, 310, 719, 329), ink, "proposal"),
    ]
    for ordinal, name in enumerate(("no", "yes", "ok")):
        top = (340, 362, 392)[ordinal]
        label = glyph(image, ocr, f"proposal-{name}-label",
                      (183, top + 2, 232, top + 18) if ordinal < 2 else (489, top + 2, 531, top + 18),
                      BLACK, f"proposal-{name}")
        if label["label"] == "YOS." and name == "yes":
            label["label"] = "YES."
        if label["label"].rstrip(".") != name.upper():
            raise VisionError("Original automatic design proposal label differs from its choice")
        row = (181, top, 839, top + 20)
        selected = image.getpixel((300, top + 8)) in audio.SELECTED_FACE
        if selected != (name == selection):
            raise VisionError("Original automatic design proposal focus has not settled")
        areas = audio.SELECTED_FACE if selected else spatial.CONTROL_FILL
        items.extend((element(f"proposal-{name}", "option" if ordinal < 2 else "button", label["label"],
                              bounds(image, row, areas), "painted-control", "proposal", selected=selected), label))
    return items


def monument_layout(image, ocr, label):
    button = monuments_control(image, label)
    actual = glyph(image, ocr, "monument-control-label", (885, 750, 965, 767), BLACK, "monument-control")
    if actual["label"] != label:
        raise VisionError(f"Original monument has not settled at {label}")
    items = [element("monument-control", "button", label, button["bounds"], "painted-control"), actual]
    if label == "BACK":
        for i, region in enumerate(((254, 129, 774, 144), (254, 144, 320, 158))):
            items.append(glyph(image, ocr, f"monument-text-{i}", region, (16, 228, 0)))
    return items


def workshop_footer(image, ocr):
    items = [
        glyph(image, ocr, "workshop-caption", (386, 582, 645, 608), stock.WORKSHOP_TEXT),
        glyph(image, ocr, "draft-status", (297, 647, 729, 674), stock.WORKSHOP_TEXT),
    ]
    if items[0]["label"] != "DESIGN WORKSHOP":
        raise VisionError("Original Workshop footer is missing")
    for name, box in (("roster-scroll-left", (9, 709, 27, 755)), ("roster-scroll-right", (746, 709, 762, 755))):
        items.append(element(name, "button", None, bounds(image, box, {(53, 61, 115), (17, 50, 79)}),
                             "painted-control"))
    for cell in NESTED.roster_cells(image, image.load()):
        col = cell["column"]
        box = cell["bounds"]
        identity = f"roster-{col}"
        x, y, right, _ = box
        text = (x + 3, y + 2, right - 3, y + 13)
        stats = NESTED.measure_glyph(image, (x + 3, y + 34, right - 3, y + 49), NESTED.ROSTER_GLYPH)
        if stats is None:
            empty_ink = bounds(image, (x + 3, y + 2, right - 3, y + 24), {NESTED.ROSTER_GLYPH})
            label = element(identity + "-label", "text", None, empty_ink, "glyph-pixels", identity)
        else:
            label = glyph(image, ocr, identity + "-label", text, NESTED.ROSTER_GLYPH, identity)
            items.append(element(identity + "-stats", "text", None, stats, "glyph-pixels", identity))
        selected = image.getpixel((x + 25, y + 34)) in {(27, 33, 31), (14, 34, 67)}
        items.extend((element(identity, "option", label["label"], box, "painted-frame", selected=selected,
                              occupied=stats is not None), label))
    for button in NESTED.preset_buttons(image, image.load(), ocr):
        identity = f"preset-{button['row']}-{button['column']}"
        items.extend((element(identity, "button", button["label"], button["bounds"], "painted-control"),
                      element(identity + "-label", "text", button["label"], button["glyph_bounds"],
                              "glyph-pixels", identity)))
    return items


def workshop_layout(driver, frame, image, vision):
    ocr = vision.vision
    render = stock.read_render(image, 1, ocr)
    window, controls = geometry.measure_open(driver, frame, vision)
    items = [element("workshop", "window", "Design Workshop", window["client_bounds"], "native-rect")]
    for identity, control in controls.items():
        x, y, right, bottom = control["painted_bounds"]
        if identity in geometry.geometry.BUTTONS:
            role = "button"
            label = glyph(image, ocr, identity + "-label", (x + 3, y + 2, right - 3, bottom - 2), BLACK, identity)
            items.append(label)
            caption = label["label"]
        else:
            role = "option"
            caption = identity.replace("-", " ").upper()
        items.append(element(identity, role, caption, control["painted_bounds"], "native-rect-and-paint", "workshop"))
    for identifier, search in (("draft-name", (375, 202, 651, 224)), ("draft-cost", (455, 225, 569, 244)),
                               ("draft-stats", (472, 417, 550, 444))):
        items.append(glyph(image, ocr, identifier, search, stock.WORKSHOP_TEXT, "workshop"))
    items.extend(workshop_footer(image, ocr))
    return items, render


def weapon_layout(image, ocr, draft):
    render = stock.read_render(image, 2, ocr)
    entries = {(entry["row"], entry["column"]) for entry in render["labelled_picker_cells"]}
    items = workshop_footer(image, ocr)
    cells = NESTED.picker_cells(image, image.load(), render)
    items.append(element("weapon-picker", "panel", "Weapon picker", union([cell["bounds"] for cell in cells]),
                         "visible-painted-frame"))
    for name, region in (("weapon-scroll-up", (793, 190, 822, 213)),
                         ("weapon-scroll-thumb", (793, 216, 822, 237)),
                         ("weapon-scroll-down", (793, 478, 822, 503))):
        items.append(element(name, "button", None, bounds(image, region, {(53, 61, 115), (17, 50, 79)}),
                             "painted-control"))
    for cell in cells:
        row, col = cell["row"], cell["column"]
        identity = f"weapon-{row}-{col}"
        x, y, right, bottom = cell["bounds"]
        occupied = (row, col) in entries
        labels = []
        if occupied:
            lines = audio.bands(range(y + 2, y + 23), lambda j: any(
                image.getpixel((i, j)) == stock.PICKER_LABEL for i in range(x + 4, right - 4)))
            for index, (top, end) in enumerate(lines):
                labels.append(glyph(image, ocr, f"{identity}-label-{index}", (x + 4, top, right - 4, end),
                                    stock.PICKER_LABEL, identity))
        name = " ".join(label["label"] for label in labels) or None
        items.append(element(identity, "option", name, cell["bounds"], "painted-frame",
                             "weapon-picker", selected=(row, col) == divmod(draft["weapon_id"], 5),
                             highlighted=cell["highlighted"], enabled=occupied))
        if occupied:
            items.extend(labels)
            items.extend((glyph(image, ocr, identity + "-metric", (x + 3, bottom - 15, right - 12, bottom - 2),
                                stock.WORKSHOP_TEXT, identity),
                          glyph(image, ocr, identity + "-value", (right - 16, bottom - 15, right - 2, bottom - 2),
                                stock.WORKSHOP_TEXT, identity)))
    return items


def production_layout(image, ocr, state):
    elements = obsolete.picker_locations(image, ocr, state)
    for name, region in production.FOOTER[:2]:
        area = bounds(image, region, spatial.CONTROL_FILL)
        left, top, right, bottom = area
        label = glyph(image, ocr, name + "-label", (left + 4, top + 2, right - 4, bottom - 2), BLACK, name)
        elements.extend((element(name, "button", label["label"], area, "painted-control", "picker"), label))
    for index, option in enumerate(state["options"]):
        x, y, right, _ = obsolete.naval.native_cell_region(index)
        for detail, (first, last) in enumerate(((y + 81, y + 94), (y + 94, y + 105))):
            region = (x + 2, first, right - 2, last)
            ink = bounds(image, region, {production.DETAIL_COLOR})
            elements.append(element(f"option-{index}-detail-{detail}", "text", option["details"][detail], ink,
                                    "native-text-and-glyphs", f"option-{index}"))
    return elements


def city_layout(image, ocr):
    title = glyph(image, ocr, "city-name", (395, 585, 634, 616), (16, 228, 0))
    if title["label"] != "GAIA'S LANDING":
        raise VisionError("Original Gaia's Landing is not open")
    items = [title]
    for name, region in (("change", (139, 713, 239, 735)), ("hurry", (139, 735, 239, 757))):
        left, top, right, bottom = bounds(image, region, spatial.CONTROL_FILL)
        label = glyph(image, ocr, name + "-label", (left + 4, top + 2, right - 4, bottom - 2), BLACK, name)
        items.extend((element(name, "button", label["label"], [left, top, right, bottom], "painted-control"), label))
    return items


def render(driver, frame, image, vision, screen, state, variant):
    ocr = vision.vision
    if image.size != (1024, 768):
        raise VisionError("Workshop lifecycle requires the unscaled original viewport")
    quote = None
    if screen == "preferences":
        items = preferences_layout(image, ocr)
    elif screen == "goals":
        items = research_layout(image, ocr, variant)
    elif screen == "breakthrough":
        items = breakthrough_layout(image, ocr, LIFECYCLE[variant])
    elif screen == "monument":
        items = monument_layout(image, ocr, variant)
    elif screen == "proposals":
        items = proposals_layout(image, ocr, variant)
    elif screen == "workshop":
        items, quote = workshop_layout(driver, frame, image, vision)
    elif screen == "weapon":
        items = weapon_layout(image, ocr, state["draft"])
    elif screen == "production":
        items = production_layout(image, ocr, state["picker"])
    elif screen == "city":
        items = city_layout(image, ocr)
    else:
        vision.require_text(image, MAP_MENU, "MENU")
        items = [
            glyph(image, ocr, "map-city", (484, 323, 582, 344), (16, 228, 0)),
            glyph(image, ocr, "turn-complete-label", (790, 574, 1007, 596), (228, 104, 24)),
        ]
        if items[1]["label"] != "TURN COMPLETE":
            raise VisionError("Original map has not reached Turn Complete")
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": items}, quote


def observe(driver, vision, frame, screen, turn, variant):
    previous = None
    error = None
    deadline = time.monotonic() + 38
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            state = current_state(driver, screen)
            if state["world"]["turn"] != turn:
                raise VisionError(f"Original turn differs: {state['world']['turn']}")
            with vision.Image.open(frame) as image:
                locations, quote = render(driver, frame, image.convert("RGB"), vision, screen, state, variant)
            point = dict(state, screen=screen, locations=locations, workshop_quote=quote)
            if point == previous:
                return point
            previous = point
        except (VisionError, ValueError) as failure:
            error = failure
            previous = None
        time.sleep(.25)
    raise ProtocolError(f"Original Workshop research checkpoint {frame.stem} did not settle: {error}")


def capture(driver, observer, vision, directory, fixture):
    source = install_fixture(driver, fixture)
    setup(driver, observer, vision, directory, fixture["seed"])
    points = []
    previous = None

    def step(action, control, screen, turn, variant=None):
        nonlocal previous
        if isinstance(control, str):
            START.base.raw_key(driver, control)
        elif control:
            driver.click(*control)
        state = observe(driver, vision, directory / f"{action}.png", screen, turn, variant)
        if previous is not None and state["world"]["turn"] == previous["world"]["turn"]:
            allowances = ("research_target", "research_accumulated") if action in {
                "choose-physics", "choose-mobility", "close-monuments", "choose-flexibility"} else ()
            for before, after in zip(previous["world"]["players"], state["world"]["players"], strict=True):
                if any(after[key] != value for key, value in before.items() if not before["is_human"] or key not in allowances):
                    raise ProtocolError(f"Original player changed unexpectedly at {action}")
            if any(previous["world"][key] != state["world"][key] for key in ("units", "bases", "map")):
                raise ProtocolError(f"Original entities changed unexpectedly at {action}")
        point = dict(state, action=action, control=list(control) if isinstance(control, tuple) else control)
        points.append(point)
        (directory / "trace-progress.json").write_text(json.dumps(points, indent=2) + "\n")
        print(f"Captured {action}", file=sys.stderr, flush=True)
        previous = state
        return point

    step("stock-auto-settings", "ctrl+p", "preferences", 1)
    step("draft-auto-off", (427, 195), "preferences", 1)
    step("cancel-auto-off", (300, 520), "map", 1)
    step("restored-auto-settings", "ctrl+p", "preferences", 1)
    step("pause-for-turns", (428, 292), "preferences", 1)
    step("disable-tutorials", (428, 172), "preferences", 1)
    step("accept-settings", (300, 496), "map", 1)
    step("research-goals", "shift+r", "goals", 1, 0)
    step("choose-physics", (627, 507), "map", 1)
    step("stock-workshop", "u", "workshop", 1)
    step("stock-weapon", (295, 315), "weapon", 1)
    START.base.raw_key(driver, "Escape")
    step("close-stock-workshop", "Escape", "map", 1)
    step("stock-city", (528, 301), "city", 1)
    step("stock-production", (187, 724), "production", 1)
    step("cancel-stock-production", (666, 515), "city", 1)
    step("close-stock-city", "Escape", "map", 1)
    START.base.raw_key(driver, "h")
    for turn in (2, 3, 4):
        step(f"end-turn-to-{turn}", (890, 584), "map", turn)
    step("physics-breakthrough", (890, 584), "breakthrough", 5, 0)
    step("next-goals", (512, 659), "goals", 5, 1)
    step("choose-mobility", (156, 315), "monument", 5, "BACK")
    step("monument-gallery", (926, 755), "monument", 5, "CLOSE")
    step("close-monuments", (926, 755), "map", 5)
    step("physics-workshop", "u", "workshop", 5)
    step("physics-weapon", (295, 315), "weapon", 5)
    START.base.raw_key(driver, "Escape")
    step("close-physics-workshop", "Escape", "map", 5)
    step("physics-city", (528, 301), "city", 5)
    step("physics-production", (187, 724), "production", 5)
    step("cancel-physics-production", (666, 515), "city", 5)
    step("close-physics-city", "Escape", "map", 5)
    step("mobility-breakthrough", (890, 584), "breakthrough", 6, 1)
    step("auto-design-proposal", (512, 659), "proposals", 6, "no")
    step("focus-show-proposals", (205, 372), "proposals", 6, "yes")
    step("focus-decline-proposals", (205, 350), "proposals", 6, "no")
    step("post-mobility-goals", (509, 401), "goals", 6, 2)
    step("choose-flexibility", (156, 315), "map", 6)
    step("mobility-workshop", "u", "workshop", 6)
    step("select-recon-rover", (275, 724), "workshop", 6)
    step("select-scout-rover", (342, 724), "workshop", 6)
    step("close-mobility-workshop", (295, 524), "map", 6)
    step("mobility-city", (528, 301), "city", 6)
    step("mobility-production", (187, 724), "production", 6)
    step("cancel-mobility-production", (666, 515), "city", 6)
    step("close-mobility-city", "Escape", "map", 6)
    step("final-auto-settings", "ctrl+p", "preferences", 6)
    step("finish", (300, 520), "map", 6)
    return source, {"trace": points}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Workshop automatic design fixture")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-auto-design-", dir=args.artifacts))
    print(f"Private original Workshop research captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        source, output = capture(driver, observer, vision, directory, case["input"])
        dependencies = (audio, geometry, obsolete, preferences, production, spatial, stock)
        fingerprint = hashlib.sha256(stock.fingerprint().encode("ascii"))
        for file in (Path(__file__), CASES, *(Path(module.__file__) for module in dependencies)):
            fingerprint.update(file.read_bytes())
        metadata = dict(driver.metadata, contract=case["algorithm"], **source, adapter_sha256=fingerprint.hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original Workshop research capture failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
