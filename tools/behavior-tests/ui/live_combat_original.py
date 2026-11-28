#!/usr/bin/env python3
"""Record a live original Scout engagement with declared initial placement."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import signal
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original as reference
from ui import multiplayer_locations_original as locations
from ui import multiplayer_setup_original as setup
from ui import spatial
from ui import workshop_production_original as production
from ui.vision import VisionError, consensus


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/live-scout-combat.json"
TIMEOUT = 35


def stage_encounter(driver, state, fixture):
    attacker, = [row for row in state["units"] if row["owner"] == 1]
    defender, = [row for row in state["units"] if row["owner"] == 2]
    target = tuple(fixture["defender_tile"])
    if target != (attacker["x"] + 1, attacker["y"] + 1):
        raise ProtocolError("declared combat tile is outside the single-step fixture")
    if tuple(fixture["attacker_tile"]) != (attacker["x"], attacker["y"]):
        raise ProtocolError("the original attacker did not start on the declared tile")
    if any((row["x"], row["y"]) == target for row in state["units"] + state["bases"]):
        raise ProtocolError("the declared defender tile is occupied")

    memory = reference.NativeMemory(driver)
    try:
        pid = int(Path(memory.file.name).parent.name)
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            os.kill(pid, signal.SIGSTOP)
            try:
                def put(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writable.fileno(), data, address) != len(data):
                        raise ProtocolError("short original combat fixture write")
                    if os.pread(writable.fileno(), len(data), address) != data:
                        raise ProtocolError("original combat fixture readback differs")

                tiles = memory.image_word(0x0094A30C)
                width = state["map"]["width"]
                source = tiles + 44 * (defender["y"] * (width // 2) + defender["x"] // 2)
                destination = tiles + 44 * (target[1] * (width // 2) + target[0] // 2)
                row = memory.read(destination, 44)
                items = struct.unpack_from("<I", row, 8)[0]
                if items & 3 or not row[4] & 2 or not memory.word(source + 8) & 2:
                    raise ProtocolError("unexpected original encounter tile visibility or occupancy")
                put(source + 8, struct.pack("<I", memory.word(source + 8) & ~2))
                put(destination + 8, struct.pack("<I", items | 2))
                put(destination + 2, bytes([(row[2] & 0xF0) | 2]))
                put(memory.address(0x00952828) + 52 * defender["runtime_id"], struct.pack("<hh", *target))
                for owner, peer in ((1, 2), (2, 1)):
                    status = memory.address(0x0096C9F8 + owner * 0x20CC + peer * 4)
                    put(status, struct.pack("<I", memory.word(status) | fixture["added_relationship_flags"]))
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()


def native_world(driver):
    live = reference.native(driver)
    owners = [unit["owner"] for unit in live["units"]]
    if len(owners) != len(set(owners)) or not set(owners) <= set(range(1, 8)):
        raise ProtocolError("combat checkpoint cannot bind every unit to its original faction identity")
    memory = reference.NativeMemory(driver)
    try:
        units = [
            {"owner": unit["owner"], "x": unit["x"], "y": unit["y"],
             "prototype": unit["prototype_name"], "damage": unit["damage"],
             "order_code": unit["order_code"], "movement_spent": unit["movement_spent"],
             "native_morale": memory.read(memory.address(0x00952828)
                                           + 52 * unit["runtime_id"] + 36, 1)[0]}
            for unit in sorted(live["units"], key=lambda row: row["owner"])
        ]
    finally:
        memory.close()
    return {"turn": live["turn"], "map": live["map"], "players": live["players"],
            "bases": live["bases"], "units": units}


def viewport(image, elements):
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": elements}


def glyph_element(image, identity, label, box, colors):
    return locations.element(identity, "text", label,
                             spatial.measure_bounds(image, box, lambda pixel: pixel in colors),
                             "glyph-pixels")


def report_button(image, label):
    return locations.element(label.lower(), "button", label,
                             spatial.measure_bounds(image, (820, 744, 1024, 768),
                                                    lambda pixel: pixel == (136, 12, 12)),
                             "painted-control")


def read_choices(vision, image, rows, button_y):
    entries, features, selected = [], [], []
    for index, center in enumerate(rows):
        box = (184, center - 9, 463, center + 9)
        label = setup.contrasted(vision.vision, image, box, dark=True)
        bounds = locations.measure_filled_control(image, 180, 840, center, (center - 14, center + 14))
        active = image.getpixel((818, center))[1] > 125
        entry = locations.element(f"row-{index}", "option", label, bounds, "painted-control")
        entry["selected"] = active
        features.append(entry)
        entries.append(label)
        if active:
            selected.append(index)
    if len(selected) != 1:
        raise VisionError("the original dialog has no unique selection")
    ok = setup.contrasted(vision.vision, image, (490, button_y - 7, 538, button_y + 11), dark=True)
    if ok != "OK":
        raise VisionError("the original dialog OK button is not visible")
    features.append(locations.element("ok", "button", ok,
                                      locations.measure_filled_control(image, 180, 840, button_y,
                                                                       (button_y - 12, button_y + 17)),
                                      "painted-control"))
    return entries, selected[0], features


DIALOG_INK = {(92, 124, 188), (132, 192, 200)}


def read_odds(vision, image):
    image = image.convert("RGB")
    header, first_line, second_line = (399, 260, 621, 281), (387, 291, 824, 309), (387, 310, 728, 330)
    caption, introduction, message = (
        setup.contrasted(vision.vision, image, box, dark=False) for box in (header, first_line, second_line)
    )
    if caption != "SECURITY CHIEF":
        raise VisionError("the original attack confirmation is not visible")
    ratio = re.search(r"ODDS ARE\s*(\d+)\s+TO\s+(\d+)", message)
    if ratio is None:
        raise VisionError(f"the original attack odds are unreadable: {message}")
    entries, selected, controls = read_choices(vision, image, (430, 452), 480)
    elements = [glyph_element(image, identity, label, box, DIALOG_INK)
                for identity, label, box in (("caption", caption, header),
                                              ("introduction", introduction, first_line),
                                              ("odds", message, second_line))]
    elements.append(locations.element("illustration", "image", "Attack illustration",
                                      spatial.measure_bounds(image, (177, 286, 379, 409),
                                                             lambda pixel: pixel == (30, 53, 30)),
                                      "painted-frame"))
    return {"odds": [int(ratio[1]), int(ratio[2])], "entries": entries, "selected": selected,
            "locations": viewport(image, elements + controls)}


def read_incoming_call(vision, image):
    image = image.convert("RGB")
    header, body = (402, 218, 618, 239), (315, 246, 832, 265)
    caption = setup.contrasted(vision.vision, image, header, dark=False)
    message = setup.contrasted(vision.vision, image, body, dark=False)
    if caption != "COMMUNICATIONS OFFICER" or "CHAIRMAN YANG" not in message:
        raise VisionError("the original incoming call from Yang is not visible")
    entries, selected, controls = read_choices(vision, image, (424, 446, 468), 498)
    elements = [glyph_element(image, "caption", caption, header, DIALOG_INK),
                glyph_element(image, "message", message, body, DIALOG_INK)]
    elements.append(locations.element("portrait", "image", "Chairman Yang portrait",
                                      spatial.measure_bounds(image, (176, 243, 310, 404),
                                                             lambda pixel: pixel == (30, 53, 30)),
                                      "painted-frame"))
    return {"entries": entries, "selected": selected, "locations": viewport(image, elements + controls)}


def read_spotted(vision, image):
    image = image.convert("RGB")
    box = (420, 522, 605, 543)
    vision.require_text(image, box, "UNIT SPOTTED")
    feature = glyph_element(image, "spotted", "UNIT SPOTTED", box, {(232, 212, 140)})
    return {"locations": viewport(image, [feature])}


def capture(driver, observer, vision, case, artifacts):
    for path in (driver.work / "game/maps").glob("*"):
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (driver.work / "game/maps/PLANET.MP").write_bytes(reference.base.arid_map())
    initial = reference.setup(driver, observer, vision, artifacts, 1)
    reference.base.raw_key(driver, "ctrl+o")
    preference = artifacts / "odds-preference.png"
    vision.wait(driver, lambda image: vision.require_text(image, (440, 210, 715, 231),
                                                           "CONFIRM ODDS BEFORE ATTACKING"),
                preference, TIMEOUT)
    if not vision.preference(vision.Image.open(preference).convert("RGB"), 220):
        driver.click(427, 220)

    def confirm_setting(image):
        if not vision.preference(image.convert("RGB"), 220):
            raise VisionError("original odds confirmation option is not selected")
        return True

    vision.wait(driver, confirm_setting, preference, TIMEOUT)
    driver.click(302, 496)
    stage_encounter(driver, initial, case["input"]["fixture"])
    reference.seed_control(driver, case["input"]["fixture"]["seed_before_encounter"])
    trace = []

    def checkpoint(identity, **data):
        trace.append({"id": identity, "world": native_world(driver), **data})

    checkpoint("staged")
    reference.base.raw_key(driver, "KP_Next")
    spotted = vision.wait(driver, lambda image: read_spotted(vision, image),
                          artifacts / "enemy-spotted.png", TIMEOUT)
    checkpoint("enemy-spotted", notice=spotted)

    reference.base.raw_key(driver, "KP_Next")
    quote = vision.wait(driver, lambda image: read_odds(vision, image),
                        artifacts / "first-odds.png", TIMEOUT)
    if quote["selected"] != 0:
        raise ProtocolError("the original attack dialog lacks its declared initial cancellation selection")
    checkpoint("first-odds", dialog=quote)

    driver.key("Enter")
    incoming = vision.wait(driver, lambda image: read_incoming_call(vision, image),
                           artifacts / "attack-cancelled.png", TIMEOUT)
    checkpoint("cancelled-incoming-call", dialog=incoming)
    driver.key("ArrowDown")

    def selected_close_call(image):
        dialog = read_incoming_call(vision, image)
        if dialog["selected"] != 1:
            raise VisionError("the original close-channel choice is still awaiting selection")
        return dialog

    incoming = vision.wait(driver, selected_close_call, artifacts / "call-close-selected.png", TIMEOUT)
    checkpoint("close-call-selected", dialog=incoming)
    driver.key("Enter")
    reference.stable(driver, vision, artifacts / "call-closed.png", TIMEOUT, initial["turn"])
    checkpoint("call-closed")

    reference.base.raw_key(driver, "KP_Next")
    quote = vision.wait(driver, lambda image: read_odds(vision, image),
                        artifacts / "second-odds.png", TIMEOUT)
    checkpoint("second-odds", dialog=quote)
    driver.key("ArrowDown")

    def selected_attack(image):
        dialog = read_odds(vision, image)
        if dialog["selected"] != 1:
            raise VisionError("the original attack option is still awaiting selection")
        return dialog

    quote = vision.wait(driver, selected_attack, artifacts / "proceed.png", TIMEOUT)
    checkpoint("proceed-selected", dialog=quote)
    driver.key("Enter")

    def promotion_notice(image):
        image = image.convert("RGB")
        header, body = (399, 260, 621, 281), (387, 307, 570, 332)
        caption = setup.contrasted(vision.vision, image, header, dark=False)
        message = setup.contrasted(vision.vision, image, body, dark=False)
        if caption != "SECURITY CHIEF" or "ACHIEVED GREEN STATUS" not in message:
            raise VisionError("the original promotion notice has not appeared")

        def text_ink(pixel):
            return pixel[2] > 100 and pixel[2] > pixel[0] * 1.1

        elements = [
            locations.element(identity, identity, label,
                              spatial.measure_bounds(image, box, text_ink), "glyph-pixels")
            for identity, label, box in (("caption", caption, header), ("promotion", message, body))
        ]
        label = setup.contrasted(vision.vision, image, (490, 421, 532, 441), dark=True)
        elements.append(locations.element("ok", "button", label,
                                          locations.measure_filled_control(image, 180, 842, 431, (417, 448)),
                                          "painted-control"))
        return {"message": message, "locations": {
            "space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": elements,
        }}

    notice = vision.wait(driver, promotion_notice, artifacts / "promotion.png", TIMEOUT)
    checkpoint("promotion", notice=notice)
    driver.key("Enter")

    def battle_milestone(image):
        image = image.convert("RGB")
        box = (253, 128, 750, 147)
        green = (16, 228, 0)
        ocr = vision.vision
        mask = production.creation.stock.label_mask(image, box, green, ocr)
        if mask is None:
            raise VisionError("the original first-battle milestone has no painted caption")
        caption = consensus([
            ocr.text(mask.resize((mask.width * scale, mask.height * scale),
                                 ocr.Image.Resampling.LANCZOS)).partition(":")[2].strip()
            for scale in (2, 3, 4)
        ])
        button = production.read_text(image, (888, 751, 958, 767), (0, 0, 0), vision.vision)
        if "FIRST PLANETARY BATTLE" not in caption or button != "BACK":
            raise VisionError("the original first-battle milestone is not visible")
        elements = [locations.element("caption", "caption", caption,
                                      spatial.measure_bounds(image, box, lambda pixel: pixel == green),
                                      "glyph-pixels")]
        elements.append(report_button(image, button))
        return {"caption": caption, "locations": {
            "space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": elements,
        }}

    milestone = vision.wait(driver, battle_milestone, artifacts / "milestone.png", TIMEOUT)
    checkpoint("first-battle-milestone", notice=milestone)
    driver.click(925, 759)

    def gallery_close(image):
        button = production.read_text(image.convert("RGB"), (888, 751, 958, 767),
                                      (0, 0, 0), vision.vision)
        if button != "CLOSE":
            raise VisionError("the original milestone gallery is not visible")
        return {"locations": viewport(image, [report_button(image.convert("RGB"), button)])}

    gallery = vision.wait(driver, gallery_close, artifacts / "gallery.png", TIMEOUT)
    checkpoint("milestone-gallery", notice=gallery)
    driver.click(925, 759)

    def settled_outcome(image):
        result = native_world(driver)
        if len(result["units"]) != 6:
            raise VisionError("the bounded Scout battle still has both participants")
        vision.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
        return result

    outcome = vision.wait(driver, settled_outcome, artifacts / "resolved.png", TIMEOUT)
    trace.append({"id": "resolved", "world": outcome})
    return {"trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Scout encounter case")
    case, = request["cases"]
    sources = (Path(__file__), Path(locations.__file__), Path(setup.__file__), Path(spatial.__file__))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in sources)
                                 + reference.fingerprint().encode()
                                 + production.fingerprint().encode()).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original combat captures: {artifacts}", file=sys.stderr, flush=True)
    observer = reference.base.FactionVision()
    vision = reference.transport.base.ContextVision()
    try:
        driver = reference.transport.base.ContextDriver(args.assets, args.wine, artifacts)
        try:
            output = capture(driver, observer, vision, case, artifacts)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                        observation="All playable factions and original battle controls and positions")
    finally:
        vision.vision.close()
        observer.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, VisionError) as error:
        print(f"Original Scout engagement trace failed: {error}", file=sys.stderr)
        sys.exit(1)
