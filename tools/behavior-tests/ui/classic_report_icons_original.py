#!/usr/bin/env python3
"""Identify and measure each original Classic report icon and its opened view."""

import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_conquer_save_resume_original as saved
from ui import classic_map_viewport_original as original_map
from ui import classic_menu_viewport_original as viewport
from ui import classic_reports_viewport_original as headquarters
from ui import classic_to_crossfire_load_original as source_save
from ui import classic_workshop_locations_original as controls
from ui import classic_workshop_viewport_original as settling


CASES = Path(__file__).with_name("cases") / "classic-report-icons.json"
REPORTS = (
    "LABORATORY SUMMARY", "SPARTAN FEDERATION BUDGET", "SPARTAN BASE OPERATIONS",
    "SPARTAN SECRET PROJECT REPORTS", "SPARTAN SATELLITE SURVEY", "SPARTAN SECURITY NEXUS",
    "SPARTAN ALPHA CENTAURI SCORE",
)


def read_other_report(image, ocr, slot):
    reader = controls.Painter(image, ocr)
    paint = headquarters.reports
    for key, name, box in (
        ("report-frame", "Upper report window", (58, 14, 741, 337)),
        ("lower-left", "Left report pane", (4, 396, 244, 595)),
        ("lower-center", "Central report pane", (254, 399, 544, 560)),
        ("lower-right", "Right report pane", (552, 395, 799, 595)),
    ):
        reader.panel(key, name, box)
    headquarters.label(reader, "heading", REPORTS[slot], (254, 20, 544, 42), paint.BLUE, "report-frame")
    headquarters.footer(reader, "close", "CLOSE", (410, 340, 637, 366), (489, 343, 556, 362))
    fields = (
        (
            ("sparta-command", "SPARTA COMMAND", (125, 72, 249, 91), paint.BLUE),
            ("ironholm", "IRONHOLM", (125, 114, 241, 132), paint.BLUE),
            ("bunker-118", "BUNKER 118", (125, 154, 250, 175), paint.BLUE),
        ),
        (
            ("project-description", "PROJECT DESCRIPTION", (26, 407, 227, 427), paint.BLUE),
            ("base-locator", "BASE LOCATOR", (606, 405, 748, 427), paint.BLUE),
        ),
        (
            ("spaceflight-status", "ORBITAL SPACEFLIGHT NOT YET ACHIEVED.", (284, 166, 519, 192), paint.BLUE),
        ),
        (
            ("formers", "FORMERS", (149, 55, 228, 71), paint.GREEN),
            ("scout-patrol", "SCOUT PATROL", (149, 97, 228, 114), paint.GREEN),
            ("unity-rover", "UNITY ROVER", (149, 140, 228, 157), paint.GREEN),
            ("terraforming", "PLANTING/TERRAFORMING", (407, 55, 544, 72), paint.GREEN),
        ),
        (
            ("objectives", "1 OBJECTIVES ACHIEVED", (80, 43, 216, 67), paint.GREEN),
            ("footer-heading", REPORTS[6], (281, 413, 526, 435), paint.BLUE),
        ),
    )
    for identity, caption, box, color in fields[slot - 2]:
        headquarters.label(reader, identity, caption, box, color)
    return {"elements": reader.elements, "report_icons": headquarters.icons(image, slot)}


def read_report(image, ocr, slot):
    if slot == 0:
        observed = headquarters.read_lab(image, ocr, "technology")
    elif slot == 1:
        observed = headquarters.read_budget(image, ocr)
    else:
        observed = read_other_report(image, ocr, slot)
    for icon in observed["report_icons"]:
        icon["label"] = REPORTS[icon["index"]]
    return dict(observed, report=REPORTS[slot], selected_index=slot)


def capture(args, folder, spec):
    origin, target = folder / "source", folder / "reports"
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
                raise ProtocolError("Unexpected existing Classic report target save")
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
                    if view in ("menu", "hq"):
                        return headquarters.read_menu(image, view == "hq")
                    if view == "report":
                        return read_report(image, ocr, step["slot"])
                    if identity == "map-loaded":
                        return original_map.read_hud(image, ocr, False, False)
                    return settling.read_map(image, ocr, 2169)

                locations = settling.settle(driver, ocr, target / f"{identity}.png", read)
                world = saved.scenario.state(driver)
                if canonical(world) != original_world:
                    raise ProtocolError(f"Original Classic report icon changed recorded actors at {identity}")
                trace.append({"id": identity, "locations": locations, "world": world})
            if copy.read_bytes() != source.read_bytes():
                raise ProtocolError("Classic report icon route changed the transferred save")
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
        raise ProtocolError("Expected the original Classic report icon route")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-report-icons-", dir=args.artifacts))
    metadata, result = capture(args, folder, case["input"])
    modules = (headquarters, controls, original_map, source_save, viewport, settling, saved)
    sources = (Path(__file__), CASES, *(Path(module.__file__) for module in modules))
    digest = sha256(b"".join(path.read_bytes() for path in sources)).hexdigest()
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=digest),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
