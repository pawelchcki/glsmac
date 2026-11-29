#!/usr/bin/env python3
"""Measure original compact Headquarters report navigation and visible content."""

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
from state_trace import original
from ui import classic_reports_viewport_original as classic
from ui import crossfire_city_viewport_original as city
from ui import crossfire_datalinks_viewport_original as setup
from ui import crossfire_menu_viewport_original as small
from ui import energy_banks_locations_original as energy
from ui import laboratory_locations_original as laboratory
from ui import original_audio_monitor as sink
from ui import spatial
from ui.save_load_locations_original import element
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-report-icons.json"
OPENING = UI / "observations/smacx-gog-2.0-crossfire-city-viewport.json"
CONTRACT = "ui.crossfire_report_icons.v1"
REPORTS = (
    "LABORATORY SUMMARY", "GAIA'S STEPDAUGHTERS BUDGET", "GAIAN BASE OPERATIONS",
    "GAIAN SECRET PROJECT REPORTS", "GAIAN SATELLITE SURVEY", "GAIAN SECURITY NEXUS",
    "GAIAN ALPHA CENTAURI SCORE",
)
FRAME = city.OUTLINE
BLUE = {(104, 140, 196)}
LIGHT = {(120, 164, 212)}
GREEN = {(88, 140, 44)}
BRIGHT = {(16, 228, 0)}
WHITE = {(255, 255, 255)}
BLACK = {(0, 0, 0)}
GOLD = {(232, 212, 140)}
ACTIVE = {(120, 164, 212), (104, 140, 196)}


def fingerprint():
    digest = sha256(city.fingerprint().encode())
    for path in (Path(__file__), CASES, OPENING, Path(classic.__file__), Path(classic.reports.__file__),
                 Path(energy.__file__), Path(laboratory.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class ReportPaint:
    """Read original glyphs, control faces and selected paint by named region."""

    def __init__(self, image, vision):
        self.image = image
        self.vision = vision
        self.elements = []

    def mark(self, name, role, label, region, colors, parent=None, **fields):
        bounds = city.bounds(self.image, region, colors)
        self.elements.append(element(name, role, label, bounds, "painted-pixels", parent, **fields))

    def panel(self, name, label, region, parent=None):
        self.mark(name, "panel", label, region, FRAME, parent)

    def text(self, name, region, colors, parent=None, expected=None, alternate=None, scales=(2, 3, 4)):
        try:
            label, bounds = laboratory.text_from_palette(self.image, self.vision, region, colors, scales)
        except VisionError as error:
            raise VisionError(f"original compact report {name} unreadable: {error}") from error
        if expected is not None and label not in (expected, alternate):
            raise VisionError(f"original compact report {name} expected {expected!r}, read {label!r}")
        label = expected if expected is not None else label
        self.elements.append(element(name, "text", label, bounds, "glyph-pixels", parent))
        return label

    def button(self, name, label, region, parent=None, selected=None, glyph_lines=None):
        left, top = region[:2]
        fields = {}
        if selected is not None:
            fields["selected"] = self.image.getpixel((left + 6, top + 7)) in ACTIVE
            if fields["selected"] != selected:
                raise VisionError(f"original compact report {name} focus has not settled")
        self.mark(name, "button", label, region, spatial.CONTROL_FILL, parent, **fields)
        x1, y1, x2, y2 = self.elements[-1]["bounds"]
        lines = glyph_lines or ((label, (x1 + 6, y1 + 3, x2 - 6, y2 - 3)),)
        for index, (caption, area) in enumerate(lines, 1):
            suffix = "label" if len(lines) == 1 else f"line-{index}"
            self.text(f"{name}-{suffix}", area, BLACK, name, caption)

    def lines(self, name, region, colors, parent):
        left, top, right, bottom = region
        pixels = self.image.load()
        groups = []
        for y in range(top, bottom):
            if any(pixels[x, y] in colors for x in range(left, right)):
                if groups and groups[-1][1] == y:
                    groups[-1][1] = y + 1
                else:
                    groups.append([y, y + 1])
        for index, (start, end) in enumerate(groups, 1):
            self.mark(f"{name}-{index}", "text", f"Visible text line {index}", (left, start, right, end), colors, parent)
        return len(groups)


def read_menu(image, vision, headquarters):
    locations = classic.read_menu(image, headquarters)
    painter = ReportPaint(image, vision)
    header = locations["headers"][1]
    ink = BLACK if headquarters else setup.MENU_TEXT
    painter.text("hq", tuple(header["glyph_bounds"]), ink, expected="HQ")
    if headquarters:
        for key, region, label in (("laboratories", (149, 294, 270, 310), "LABORATORIES STATUS..."),
                                   ("energy-banks", (149, 309, 250, 324), "ENERGY BANKS...")):
            painter.text(key, region, setup.MENU_TEXT, expected=label)
    return {"menu": locations, "elements": painter.elements}


def read_map(image, vision):
    result = setup.read_map(image, vision)
    result["commlink"] = setup.text(image, vision, (689, 360, 785, 382), setup.HUD_TEXT, "COMMLINK")
    result["year"] = setup.text(image, vision, (561, 558, 674, 577), {(60, 148, 124)}, "MISSION YEAR 2101")
    return result


def report_chrome(painter, slot):
    for identity, name, region in (
        ("upper-pane", "Report", (74, 13, 725, 337)),
        ("left-pane", "Left report pane", (4, 396, 245, 595)),
        ("summary-pane", "Central report summary", (255, 398, 545, 522)),
        ("right-pane", "Right report pane", (552, 396, 799, 595)),
        ("navigation", "Report icon navigation", (248, 532, 547, 596)),
    ):
        painter.panel(identity, name, region)
    alternate = "GAIAN SEGRET PROJECT REPORTS" if slot == 3 else None
    painter.text("heading", (237, 19, 562, 41), BLUE, "upper-pane", REPORTS[slot], alternate)
    painter.text("summary-heading", (274, 413, 525, 436), BLUE, "summary-pane",
                 {0: "GAIAN LABORATORY SUMMARY", 1: "GAIAN ENERGY ALLOCATION"}.get(slot, REPORTS[slot]), alternate)
    painter.button("datalinks", "DATALINKS", (151, 340, 400, 366))
    painter.button("close", "CLOSE", (399, 340, 649, 366))
    icons = classic.icons(painter.image, slot)
    for item, label in zip(icons, REPORTS, strict=True):
        item["label"] = label
    return icons


def read_laboratory(painter):
    painter.panel("technology-card", "Centauri Ecology card", (301, 104, 500, 302), "upper-pane")
    painter.text("technology-title", (313, 110, 485, 131), WHITE, "technology-card", "CENTAURI ECOLOGY")
    painter.text("technology-level", (351, 130, 447, 150), GREEN, "technology-card", "EXPLORE 1")
    painter.mark("technology-emblem", "graphic", "Centauri Ecology emblem", (371, 152, 433, 205), GREEN, "technology-card")
    painter.lines("technology-description", (305, 207, 493, 293), BLUE, "technology-card")
    for name, label, region, lines in (
        ("centauri-empathy", "CENTAURI EMPATHY", (523, 132, 722, 180),
         (("CENTAURI EMPATHY", (544, 145, 702, 164)),)),
        ("ecological-engineering", "ECOLOGICAL ENGINEERING", (523, 187, 722, 235),
         (("ECOLOGICAL", (550, 194, 692, 210)), ("ENGINEERING", (550, 211, 692, 228)))),
        ("field-modulation", "FIELD MODULATION", (523, 244, 722, 290),
         (("FIELD MODULATION", (543, 257, 702, 276)),)),
    ):
        painter.button(name, label, region, "upper-pane", glyph_lines=lines)
    painter.button("technology", "TECHNOLOGY", (11, 405, 124, 431), "left-pane", True)
    painter.button("bases", "BASES", (124, 405, 237, 431), "left-pane", False)
    painter.text("owned-technology", (13, 436, 134, 457), BRIGHT, "left-pane", "CENTAURI ECOLOGY",
                 "CENTAURI ECOLOOY", scales=(4, 5, 6))
    painter.text("progress-title", (605, 405, 742, 426), BLUE, "right-pane", "TECH PROGRESS", "TEGH PROGRESS")
    for name, top, color in (("explore", 448, GREEN), ("discover", 490, {(173, 196, 192)}),
                             ("build", 531, GOLD), ("conquer", 573, {(218, 134, 119)})):
        painter.text(f"{name}-progress", (563, top, 672, top + 17), color, "right-pane")
    painter.lines("breakthrough-forecast", (82, 41, 707, 60), BLUE | GREEN, "upper-pane")
    painter.lines("laboratory-counters", (296, 435, 506, 466), GREEN, "summary-pane")


def read_budget(painter, reserves):
    painter.panel("budget-summary", "Budget summary", (78, 41, 399, 335), "upper-pane")
    painter.panel("base-budget", "Selected base budget", (400, 41, 722, 335), "upper-pane")
    painter.text("budget-summary-title", (195, 45, 294, 61), BLUE, "budget-summary", "SUMMARY")
    painter.text("base-budget-title", (456, 45, 656, 61), BLUE, "base-budget", "GAIA'S LANDING BUDGET")
    painter.text("energy-reserves", (85, 68, 250, 89), BRIGHT, "budget-summary", "ENERGY RESERVES:")
    actual = painter.text("energy-reserve-digits", (362, 68, 395, 89), BRIGHT, "budget-summary")
    if actual != str(reserves):
        raise VisionError(f"compact report reserve {actual!r} differs from the original treasury")
    for name, top, label in (
        ("total-income", 98, "TOTAL INCOME:"), ("total-maintenance", 112, "TOTAL MAINTENANCE:"),
        ("total-loan", 126, "TOTAL LOAN:"), ("net-income", 153, "NET INCOME:"),
    ):
        painter.text(name, (85, top, 250, top + 15), BRIGHT, "budget-summary", label)
        painter.mark(f"{name}-value", "text", f"{label} value", (345, top, 397, top + 15), BRIGHT,
                     "budget-summary")
    painter.text("headquarters-maintenance", (405, 67, 523, 85), GREEN, "base-budget", "HEADQUARTERS")
    painter.text("base-total-cost", (405, 99, 530, 118), BRIGHT, "base-budget", "TOTAL COST:")
    painter.text("base-expenditures", (23, 405, 221, 425), BLUE, "left-pane", "BASE EXPENDITURES")
    painter.text("maintenance-costs", (585, 405, 774, 425), BLUE, "right-pane", "MAINTENANCE COSTS")
    painter.text("base-expenses", (12, 426, 147, 445), BRIGHT, "left-pane", "GAIA'S LANDING")


def read_operations(painter, stock):
    for index, label in enumerate(("PRODUCTION", "CITIZENS", "GARRISON")):
        left = 80 + index * 213
        painter.button(label.lower(), label, (left, 41, left + 213, 66), "upper-pane", index == 0)
    painter.panel("gaia-row", "Gaia's Landing", (79, 67, 721, 115), "upper-pane")
    painter.text("base-name", (125, 73, 239, 93), BLUE, "gaia-row", "GAIA'S LANDING")
    painter.text("project", (374, 82, 441, 101), GOLD, "gaia-row", "FORMERS")
    painter.text("build-progress", (611, 81, 718, 100), BRIGHT, "gaia-row", f"({stock}/16) TURNS: 7")
    for index, label in enumerate(("GOVERNOR", "BEST BASES")):
        left = 11 + index * 113
        painter.button(label.lower().replace(" ", "-"), label, (left, 405, left + 113, 431),
                       "left-pane", index == 0)
    for index, label in enumerate(("SELECT ALL", "SET TO EXPLORE", "SET TO DISCOVER", "SET TO BUILD",
                                   "SET TO CONQUER", "ADVANCED SETTINGS", "TURN GOVERNOR OFF")):
        top = 431 + 22 * index
        painter.button(f"governor-{index}", label, (11, top, 238, top + 22), "left-pane")
    painter.text("base-locator", (604, 405, 748, 426), BLUE, "right-pane", "BASE LOCATOR")


def read_projects(painter):
    painter.text("project-description", (26, 403, 223, 425), BLUE, "left-pane", "PROJECT DESCRIPTION")
    painter.lines("project-help", (12, 429, 233, 462), BLUE, "left-pane")
    painter.text("base-locator", (604, 405, 748, 426), BLUE, "right-pane", "BASE LOCATOR")
    if not (GREEN | BRIGHT).isdisjoint(painter.image.crop((82, 44, 715, 332)).getdata()):
        raise VisionError("original stock Secret Projects picker has a visible project")


def read_satellite(painter):
    painter.button("satellite-summary", "SATELLITE SUMMARY", (79, 41, 400, 65), "upper-pane", True)
    painter.button("orbital-attack", "ORBITAL ATTACK VIEW", (400, 41, 721, 65), "upper-pane", False)
    painter.text("orbit-status", (280, 165, 521, 191), BLUE, "upper-pane", "ORBITAL SPACEFLIGHT NOT YET ACHIEVED.")
    painter.lines("satellite-production-help", (12, 404, 236, 535), BLUE, "left-pane")
    painter.lines("satellite-defense-help", (563, 404, 789, 514), BLUE, "right-pane")


def read_security(painter):
    for name, label, task, top in (("formers", "FORMERS", "PLANTING/TERRAFORMING", 43),
                                   ("scout", "SCOUT PATROL", "EXPLORE/DEFENSE, 1/1/1", 86)):
        painter.mark(f"{name}-row", "panel", label, (80, top, 719, top + 42), {(59, 90, 51)}, "upper-pane")
        painter.text(name, (151, top + 10, 235, top + 30), GREEN, f"{name}-row", label)
        painter.text(f"{name}-task", (410, top + 10, 544, top + 30), GREEN, f"{name}-row", task)
        painter.lines(f"{name}-counts", (558, top + 10, 703, top + 31),
                      GREEN | BRIGHT | {(255, 0, 0)}, f"{name}-row")
    painter.text("unit-types", (70, 405, 180, 426), BLUE, "left-pane", "UNIT TYPES")
    painter.lines("aggregate-unit-counts", (12, 429, 235, 511), GREEN | BRIGHT, "left-pane")
    painter.text("automate-units-heading", (590, 405, 752, 426), BLUE, "right-pane", "AUTOMATE UNITS")
    for index, label in enumerate(("SELECT ALL", "AUTOMATE UNITS", "CANCEL ORDERS")):
        top = 429 + index * 22
        painter.button(f"orders-{index}", label, (561, top, 789, top + 24), "right-pane")


def read_score(painter):
    score = {}
    for name, top, color, caption, number in (
        ("population", 43, GREEN, "POPULATION", "+1"), ("technology", 57, GREEN, "TECHNOLOGY", "+1"),
        ("total", 85, BRIGHT, "ALPHA CENTAURI SCORE", "2"),
    ):
        painter.text(f"score-{name}", (82, top, 229, top + 19), color, "upper-pane", caption)
        score[name] = painter.text(f"score-{name}-value", (695, top, 717, top + 19), color, "upper-pane", number)
    return score


def read_report(image, vision, slot, reserves, stock):
    painter = ReportPaint(image, vision)
    icons = report_chrome(painter, slot)
    render = {}
    if slot == 0:
        read_laboratory(painter)
    elif slot == 1:
        read_budget(painter, reserves)
        render["reserves"] = reserves
    elif slot == 2:
        read_operations(painter, stock)
    elif slot == 3:
        read_projects(painter)
    elif slot == 4:
        read_satellite(painter)
    elif slot == 5:
        read_security(painter)
    else:
        render["score"] = read_score(painter)
    return {"report": REPORTS[slot], "selected_index": slot, "report_icons": icons,
            "elements": painter.elements, **render}


def click(driver, step, previous):
    if "icon" in step:
        icon = previous["locations"]["report_icons"][step["icon"]]
        target, bounds = f"icon-{icon['index']}", icon["bounds"]
    elif "control" in step:
        target = step["control"]
        if target == "menu":
            bounds = previous["locations"][target]["bounds"]
        else:
            item, = [item for item in previous["locations"]["elements"] if item["id"] == target]
            bounds = item["bounds"]
    else:
        return None
    left, top, right, bottom = bounds
    position = [(left + right) // 2, (top + bottom) // 2]
    driver.click(*position)
    return {"target": target, "position": position}


def capture(args, case, folder):
    spec = case["input"]
    if spec["viewport"] != list(city.SIZE):
        raise ProtocolError("original compact HQ reports require a physical 800×600 X display")
    compact, = read_json(OPENING)["observations"]
    with ExitStack() as close:
        audio = close.enter_context(sink.private_sink(folder))
        driver = small.start_small(args, folder)
        close.callback(driver.close)
        driver.env["PULSE_SERVER"] = audio["PULSE_SERVER"]
        driver.env["PULSE_SINK"] = sink.SINK
        vision = MenuVision()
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
        world = original.native(driver)
        reserves = energy.read_savings(driver)
        if world != compact["output"]["world"] or reserves["1"] != 11:
            raise ProtocolError("original compact reports require the accepted stock opening and reserves")
        base, = [item for item in world["bases"] if item["owner"] == 1]
        trace = []
        for step in spec["steps"]:
            action = click(driver, step, trace[-1]) if trace else None

            def read(image):
                if step["view"] == "report":
                    return read_report(image, vision, step["slot"], reserves["1"], base["raw_minerals"])
                if step["view"] in ("menu", "hq"):
                    return read_menu(image, vision, step["view"] == "hq")
                return read_map(image, vision)

            locations = setup.settle(driver, vision, folder / f"{step['id']}.png", read)
            if original.native(driver) != world or energy.read_savings(driver) != reserves:
                raise ProtocolError(f"original report navigation changed a guarded native field at {step['id']}")
            trace.append({"id": step["id"], "action": action, "locations": locations})
        if small.device(driver) != display:
            raise ProtocolError("original display changed during report navigation")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                        map_sha256=sha256(terrain).hexdigest(), ocr_version=vision.version,
                        ocr_model_sha256=vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": list(city.SIZE), "desktop": display,
                      "audio_route": "private-null-sink", "world": world, "energy_reserves": reserves, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original compact Headquarters report icons")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-report-icons-800-", dir=args.artifacts))
    print(f"Private original compact Headquarters captures: {folder}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, folder)
    if initial != metadata["adapter_sha256"] or initial != fingerprint():
        raise ProtocolError("original compact HQ recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px HQ report capture failed: {error}")
