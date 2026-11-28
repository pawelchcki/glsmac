#!/usr/bin/env python3
"""Observe the original two-seat Hotseat wizard and first complete round."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original as reference
from state_trace.run import read_json
from ui import multiplayer_setup_original as controls
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/hotseat-first-round.json"
TIMEOUT = 30
FACTIONS = range(1, 8)


def caption(vision, driver, path, box, fragment):
    def read(image):
        text = controls.contrasted(vision.vision, image.convert("RGB"), box, dark=False)
        if fragment not in text:
            raise VisionError(f"waiting for {fragment}")
        return text

    return vision.wait(driver, read, path, TIMEOUT)


def menu_choose(driver, vision, path, label, startup=False):
    if startup:
        _, entries = controls.observe(driver, vision.vision, path, 55, startup=True)
        options = {row["text"]: (row["x"], row["y"]) for row in entries}
    else:
        _, options = controls.settle(driver, vision.vision, path, TIMEOUT)
    if label not in options:
        raise ProtocolError(f"missing original Hotseat setup control: {label}")
    driver.click(*options[label])


def observe_roster(driver, observer, path, selected):
    frame = observer.wait(driver, path, TIMEOUT)
    if frame["screen"] != "factions" or frame["selected"] != selected or frame["random"]:
        raise ProtocolError("unexpected original Hotseat roster selection")
    return frame["items"]


def accept_leader(driver, observer, path):
    driver.click(494, 286)
    frame = observer.wait(driver, path, TIMEOUT)
    if frame["screen"] != "name" or len(frame["values"]) != 1:
        raise ProtocolError("original Hotseat leader dialog did not open")
    driver.click(676, 738)
    return frame["values"][0]


def setup(driver, observer, vision, directory):
    for map_file in (driver.work / "game/maps").glob("*"):
        if map_file.is_file() and map_file.suffix.lower() == ".mp":
            map_file.unlink()
    (driver.work / "game/maps/PLANET.MP").write_bytes(reference.base.arid_map())
    driver.reset()
    for index, action in enumerate((
        "MULTIPLAYER", "HOTSEAT/PLAY-BY-EMAIL", "OK", "NEW MULTIPLAYER GAME", "LOAD MAP FILE",
    )):
        menu_choose(driver, vision, directory / f"menu-{index}.png", action, startup=index == 0)
    vision.wait(driver, lambda image: vision.require_text(image, (365, 160, 676, 192), "LOAD"),
                directory / "map-file.png", TIMEOUT)
    vision.wait(driver, vision.map_choice, directory / "map-name.png", TIMEOUT)
    driver.click(430, 225)
    driver.click(445, 521)
    menu_choose(driver, vision, directory / "difficulty.png", "CITIZEN")
    menu_choose(driver, vision, directory / "rules.png", "PLAY WITH STANDARD RULES")

    observer.wait(driver, directory / "roster-presets.png", TIMEOUT)
    driver.click(135, 88)
    driver.click(550, 147)
    roster = observe_roster(driver, observer, directory / "base-roster.png", 0)
    gaia = accept_leader(driver, observer, directory / "gaian-name.png")
    first = caption(vision, driver, directory / "first-seat.png", (193, 340, 523, 365), "GAIANS")
    driver.click(240, 445)
    driver.click(355, 475)

    observe_roster(driver, observer, directory / "second-faction.png", 0)
    driver.click(494, 286)
    duplicate = caption(vision, driver, directory / "duplicate-warning.png",
                        (193, 365, 539, 393), "ALREADY BEEN TAKEN")
    driver.click(513, 410)
    driver.click(550, 166)
    observe_roster(driver, observer, directory / "hive-roster.png", 1)
    hive = accept_leader(driver, observer, directory / "hive-name.png")
    second = caption(vision, driver, directory / "two-seats.png", (193, 351, 523, 371), "THE HIVE")
    reference.seed_control(driver, 1)
    driver.key("Enter")
    return [
        {"id": "first-roster", "items": roster, "leader_name": gaia},
        {"id": "first-seat", "participants": [first]},
        {"id": "duplicate-faction", "message": duplicate},
        {"id": "two-seats", "participants": [first, second], "second_leader_name": hive},
    ]


def native_world(driver):
    memory = reference.NativeMemory(driver)
    try:
        year = memory.image_word(0x009A64D4)
        width, height = (memory.image_word(address) for address in (0x00949870, 0x00949874))
        human = memory.read(memory.address(0x009A64E8), 1)[0]
        alive = memory.read(memory.address(0x009A64E9), 1)[0]
        if (width, height, human, alive & 0xFE) != (40, 80, 6, 0xFE):
            raise ProtocolError("unexpected Hotseat map or faction roster")
        mode = memory.image_word(0x00939288, signed=True)
        selection = memory.image_word(0x0093928C, signed=True)
        active = memory.image_word(0x00939284, signed=True)
        if active not in (1, 2) or mode not in (0, 1):
            raise ProtocolError("unknown Hotseat human turn or selection mode")
        if (memory.image_word(0x009A64C8), memory.image_word(0x009A64CC)) != (7, 7):
            raise ProtocolError("Hotseat opening scenario requires seven units and seven bases")

        def position(raw):
            x, y = struct.unpack_from("<hh", raw)
            if not 0 <= x < width or not 0 <= y < height or x % 2 != y % 2:
                raise ProtocolError("invalid Hotseat entity position")
            return {"x": x, "y": y}

        units, bases = [], []
        for index in range(7):
            unit = memory.read(memory.address(0x00952828) + 52 * index, 52)
            base = memory.read(memory.address(0x0097D040) + 308 * index, 308)
            units.append({"slot": index, "faction": unit[14], **position(unit),
                          "prototype": struct.unpack_from("<h", unit, 10)[0],
                          "damage": unit[16], "order": unit[17], "movement_spent": unit[40]})
            bases.append({"slot": index, "faction": base[4], **position(base),
                          "population": base[6], "minerals": struct.unpack_from("<i", base, 64)[0],
                          "project": struct.unpack_from("<i", base, 80)[0]})
        if any({row["faction"] for row in group} != set(FACTIONS) for group in (units, bases)):
            raise ProtocolError("missing Hotseat unit or base owner")
        technologies = memory.read(memory.address(0x009A6670), 89)
        players = [
            {"slot": slot, "human": bool(human & (1 << slot)),
             "faction": memory.text(memory.address(0x00946A54) + slot * reference.STRIDE),
             "technology_ids": [index for index, flags in enumerate(technologies) if flags & (1 << slot)],
             "research_target": memory.image_word(0x0096CDAC + slot * 0x20CC, signed=True),
             "science": memory.image_word(0x0096CDA8 + slot * 0x20CC, signed=True)}
            for slot in FACTIONS
        ]
        return {"year": year, "map": {"width": width, "height": height},
                "active_faction": active, "selection_mode": mode, "selected_unit": selection,
                "players": players, "units": units, "bases": bases}
    finally:
        memory.close()


def world_checkpoint(driver, vision, path, checkpoint, active, year, mode, player=None):
    pending = player is not None

    def read(image):
        image = image.convert("RGB")
        world = native_world(driver)
        if (world["active_faction"], world["year"], world["selection_mode"]) != (active, year, mode):
            raise VisionError("Hotseat turn or selection has not settled")
        result = {"id": checkpoint, "screen": "handoff" if pending else "map", "world": world}
        if pending:
            heading = controls.contrasted(vision.vision, image, (405, 307, 625, 334), dark=False)
            if heading != "NEXT PLAYER TURN":
                raise VisionError("Hotseat handoff is missing")
            name = controls.contrasted(vision.vision, image, (402, 349, 625, 374), dark=False)
            label = controls.contrasted(vision.vision, image, (426, 389, 602, 414), dark=False)
            if player not in name or label != f"MISSION YEAR {2100 + year}":
                raise VisionError("unexpected Hotseat handoff identity")
            dark = all(image.getpixel((x, y)) == (0, 0, 0)
                       for x in range(12, 1024, 23) for y in range(15, 243, 19))
            result["handoff"] = {"heading": heading, "leader": name, "year_label": label,
                                 "upper_viewport_black": dark}
        else:
            vision.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
        return result

    return vision.wait(driver, read, path, TIMEOUT)


def capture(driver, observer, vision, directory):
    result = setup(driver, observer, vision, directory)

    def capture_world(checkpoint, active, year, mode, player=None):
        result.append(world_checkpoint(driver, vision, directory / f"{checkpoint}.png",
                                       checkpoint, active, year, mode, player))

    capture_world("gaian-handoff", 1, 1, 0, "GAIANS")
    driver.key("Enter")
    vision.wait(driver, lambda image: vision.require_text(image, (19, 567, 479, 601), "COLONY POD"),
                directory / "gaian-intro.png", TIMEOUT)
    driver.click(360, 737)
    capture_world("gaian-map", 1, 1, 1)
    reference.base.raw_key(driver, "h")
    capture_world("gaian-held", 1, 1, 0)
    driver.key("Enter")
    capture_world("hive-handoff", 2, 1, 0, "THE HIVE")
    driver.key("Enter")
    capture_world("hive-map", 2, 1, 1)
    reference.base.raw_key(driver, "h")
    capture_world("hive-held", 2, 1, 0)
    driver.key("Enter")
    capture_world("gaian-next-year", 1, 2, 0, "GAIANS")
    return {"trace": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Hotseat first round")
    case, = request["cases"]
    adapter = hashlib.sha256(Path(__file__).read_bytes() + reference.fingerprint().encode()
                             + Path(controls.__file__).read_bytes()).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private Hotseat captures: {directory}", file=sys.stderr, flush=True)
    observer = reference.base.FactionVision()
    vision = reference.transport.base.ContextVision()
    try:
        driver = reference.transport.base.ContextDriver(args.assets, args.wine, directory)
        try:
            output = capture(driver, observer, vision, directory)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=adapter,
                        map_sha256=hashlib.sha256(reference.base.arid_map()).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256,
                        observation="Rendered Hotseat controls and stable all-player native state")
    finally:
        vision.vision.close()
        observer.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError) as error:
        print(f"Original Hotseat trace failed: {error}", file=sys.stderr)
        sys.exit(1)
