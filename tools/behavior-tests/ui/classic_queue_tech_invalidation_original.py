#!/usr/bin/env python3
"""Observe original Classic production after removing a queued facility's prerequisite."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_queued_facility_original as eligible


base, queue, hq = eligible.base, eligible.queue, eligible.hq
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-queue-tech-invalidation.json"
ELIGIBLE = DIRECTORY / "observations/smac-gog-classic-queued-facility.json"
QUEUED_PREFIX_LENGTH = 13


def fingerprint():
    digest = hashlib.sha256(eligible.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, ELIGIBLE, eligible.prior.CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def revoked_picker(image, ocr, step):
    picker, details = queue.production_picker(image, ocr, step["card"], 0)
    paint = {
        "base": hq.text(image, ocr, (392, 585, 634, 619), {queue.city.TITLE}, base.create.COLONY),
        "project": hq.text(image, ocr, (20, 640, 128, 657), {(53, 61, 115)}, eligible.unit_turn.SCOUT),
        "picker": picker,
        "queue": eligible.waiting_queue(image, ocr, step["waiting"], step["focus"]),
    }
    return {"paint": paint, "private": {"picker_forecast_bounds": details}}


def turn_map(image, ocr, step):
    observed = eligible.map_later(image, ocr, {"year": step["year"]})
    anchor = observed["private"]["anchor"]
    color = {base.create.MAP_LABEL}
    project = hq.text(image, ocr, anchor["production"]["bounds"], color, "(FORMERS)")
    cx, cy, _, _ = anchor["caption"]["bounds"]
    left, top, right, bottom = project["bounds"]
    observed["paint"]["project"] = {
        "label": project["label"], "bounds": [left - cx, top - cy, right - cx, bottom - cy],
        "space": "base-caption-top-left-pixels",
    }
    if step.get("notice"):
        notice = "GAIA'S LANDING BUILDS SCOUT PATROL. 1 ITEM LEFT IN PRODUCTION QUEUE."
        observed["paint"]["notice"] = hq.text(image, ocr, (290, 584, 744, 603), {base.hud.TEAL_TEXT},
                                               notice, alternate=notice.replace(" LEFT IN ", " LEFTIN "))
    return observed


def formers_report(image, ocr):
    operations, layout = eligible.operations, eligible.layout
    if image.getpixel((206, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Classic production invalidation did not open the Production tab")
    ink = {layout.TEXT_GREEN}
    ratio = hq.text(image, ocr, (709, 69, 772, 89), ink, "(2/20)")
    estimate, estimate_bounds = hq.lab.text_from_palette(image, ocr, (815, 69, 834, 89), ink, (3, 4, 5))
    if not estimate.isdecimal() or int(estimate) <= 0:
        raise base.vision.VisionError(f"Classic production invalidation forecast is unreadable: {estimate!r}")
    return {
        "paint": {
            "title": hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS"),
            "controls": [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS],
            "panes": {name: hq.bounds(image, region, {color}) for name, (region, color) in layout.PANES.items()},
            "governor": operations.lower_tabs(image, ocr, "governor"),
            "row": {
                "bounds": hq.bounds(image, layout.ROW_REGION, {layout.ROW_EDGE}),
                "city": hq.text(image, ocr, (236, 61, 402, 76), {operations.BLUE}, base.create.COLONY),
                "status": hq.text(image, ocr, (235, 82, 385, 98), {operations.BLUE}, "GOVERNOR OFF"),
                "project": hq.text(image, ocr, (487, 69, 612, 89), {operations.GREEN, layout.TEXT_GOLD}, eligible.FORMERS),
                "stock": {"amount": 2, "cost": 20, "bounds": ratio["bounds"]},
                "forecast_bounds": hq.bounds(image, (775, 69, 834, 89), ink),
            },
            "year": eligible.campaign(image, ocr, 2102),
        },
        "private": {"reserves": hq.map_reserves(image, ocr)[1], "forecast": int(estimate),
                    "forecast_digit_bounds": estimate_bounds},
    }


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    if view == "revoked-picker":
        return revoked_picker(image, ocr, step)
    if view == "skip-map":
        # The eligible route's two-item notice is observed in the previous pack.
        return turn_map(image, ocr, step)
    if view == "skip-report":
        return formers_report(image, ocr)
    if view == "editor-off":
        observed = eligible.prior.observe(image, ocr, menu_ocr, {"view": "pre-map"}, False)
        observed["paint"]["editor_off"] = hq.text(image, ocr, (407, 521, 617, 543), {(232, 212, 140)},
                                                   "SCENARIO EDITOR DEACTIVATED.")
        return observed
    observed = eligible.observe(image, ocr, menu_ocr, step)
    if view == "facility-city" and step.get("after_turn"):
        observed["paint"]["stock_grid"] = eligible.minerals.stock_grid(image, 2)
    return observed


def capture(driver, ocr, menu_ocr, folder, setup, steps, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic queue invalidation differs from the accepted Gaian landing")
    with ocr.Image.open(folder / "map-after-close.png") as screenshot:
        image = screenshot.convert("RGB")
        tile = base.create.tile_view(image, ocr)["coordinates"]
        anchor = eligible.governor.map_anchor(image, ocr)
        reserves = hq.map_reserves(image, ocr)[1]["amount"]
    trace, private = [], {}
    for step in (*setup, *steps):
        identity = step["id"]
        queue.execute(driver, step["actions"])
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                    lambda image: observe(image, ocr, menu_ocr, step))
        raw = point.pop("private", {})
        if "reserves" in raw and not step.get("after_turn") and eligible.unit_turn.amount(raw["reserves"]) != reserves:
            raise ProtocolError(f"Classic queue invalidation changed pre-turn treasury at {identity}")
        if "tile" in raw:
            observed = raw.get("anchor", raw.get("map_anchor"))
            if raw["tile"]["coordinates"] != tile or any(observed[key] != anchor[key] for key in ("base_marker", "caption")):
                raise ProtocolError(f"Classic queue invalidation lost the measured base/tile at {identity}")
        if identity in ("formers-active", "formers-support"):
            before = private["picker-cancel"]["intakes"]
            changes = {name: entry["amount"] - before[name]["amount"] for name, entry in raw["intakes"].items()}
            if any(changes.values()):
                raise ProtocolError(f"Classic queue invalidation changed measured city intake: {changes}")
            point["paint"]["intake_changes"] = changes
        private[identity] = raw
        trace.append({"id": identity, "view": step["view"], **point})
        if len(trace) <= len(setup) and trace[-1] != accepted["trace"][len(trace) - 1]:
            raise ProtocolError(f"Classic queue invalidation differs from the eligible setup at {identity}")
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    forecasts = [private[identity]["turn_estimate"]["amount"] for identity in ("formers-active", "formers-support")]
    if forecasts[0] != forecasts[1] or forecasts[0] != private["formers-at-two"]["forecast"]:
        raise ProtocolError("Classic queue invalidation city and report forecasts differ")
    (folder / "private-readbacks.json").write_text(json.dumps(private, indent=2) + "\n")
    return {"prefix": prefix, "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "trace": trace,
            "preserved": {"selected_tile": True, "map_base_anchor": True, "pre_turn_treasury": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic production invalidation case")
    case, = request["cases"]
    config = case["input"]
    eligible_cases = read_json(eligible.CASES)
    control, = (entry["input"] for entry in eligible_cases["cases"] if entry["id"] == config["setup_prefix"])
    accepted = validate_observations(read_json(ELIGIBLE), eligible_cases)[config["setup_prefix"]]
    opening, = (entry["input"]["steps"] for entry in read_json(eligible.prior.CASES)["cases"]
                if entry["id"] == control["setup_prefix"])
    setup = (*opening[:eligible.SETUP_LENGTH], *control["steps"][:QUEUED_PREFIX_LENGTH])
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-queue-tech-invalidation-", dir=args.artifacts))
    print(f"Private original Classic production invalidation: {folder}", file=sys.stderr, flush=True)
    initial = fingerprint()
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        menu_ocr = base.edit.menus.glyphs.IngameMenuVision()
        close.callback(menu_ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, menu_ocr, folder, setup, config["steps"], accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic production invalidation recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
