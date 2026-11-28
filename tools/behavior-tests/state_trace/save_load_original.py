#!/usr/bin/env python3
"""Record actual original Save and Load controls and all-player world checkpoints."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original as reference
from state_trace.run import read_json
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/save-load.json"
FILE_NAME = "TRACE.SAV"
TITLE_BOX = (365, 160, 676, 192)
TIMEOUT = 20


def wait_text(driver, vision, path, box, label):
    vision.wait(driver, lambda image: vision.require_text(image, box, label), path, TIMEOUT)


def wait_contrasted_text(driver, vision, path, box, label, foreground):
    def read_text(image):
        crop = image.convert("RGB").crop(box)
        mask = vision.Image.new("L", crop.size)
        mask.putdata([0 if foreground(pixel) else 255 for pixel in crop.getdata()])
        mask = vision.vision.ImageOps.expand(mask, 8, 255)
        readings = [vision.vision.text(mask.resize((mask.width * scale, mask.height * scale),
                                                  vision.Image.Resampling.LANCZOS))
                    for scale in (2, 3, 4)]
        expected = label.replace(" ", "")
        if sum(reading.replace(" ", "") == expected for reading in readings) < 2:
            raise VisionError(f"waiting for original {label} text")
        return True

    vision.wait(driver, read_text, path, TIMEOUT)


def wait_map(driver, vision, path):
    wait_text(driver, vision, path, (785, 572, 1013, 598), "TURN COMPLETE")

    def read_map(image):
        # The Save and Load selectors leave the turn button visible underneath.
        # Require the same map panel outside the selectors but inside summary UI.
        for label, box in (
            ("SAVE", TITLE_BOX),
            ("LOAD", TITLE_BOX),
            ("DIFFICULTY LEVEL", (230, 255, 770, 288)),
        ):
            try:
                vision.require_text(image, box, label)
            except VisionError:
                continue
            raise VisionError(f"original {label} dialog is still open")
        return True

    vision.wait(driver, read_map, path, TIMEOUT)


def capture(driver, observer, vision, case, artifacts):
    for path in (driver.work / "game/maps").iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (driver.work / "game/maps/PLANET.MP").write_bytes(reference.base.arid_map())
    initial = reference.setup(driver, observer, vision, artifacts, reference.FIXTURE["reference_rng_seed"])
    identities = reference.Identity(initial)
    save = driver.work / "game" / "saves" / FILE_NAME
    if save.exists():
        raise ProtocolError("persistence fixture already contains its test save")
    points = []
    screen = "map"
    for action in case["input"]["actions"]:
        step = action["kind"]
        path = artifacts / (action["id"] + ".png")
        if step == "open-save":
            reference.base.raw_key(driver, "ctrl+s")
            wait_text(driver, vision, path, TITLE_BOX, "SAVE")
            screen = "save"
        elif step == "cancel-save":
            driver.click(580, 513)
            wait_map(driver, vision, path)
            screen = "map"
        elif step == "name-save":
            subprocess.run(["xdotool", "type", "--clearmodifiers", "--delay", "90", FILE_NAME],
                           env=driver.env, check=True, timeout=10)
            wait_contrasted_text(driver, vision, path, (365, 478, 433, 494), FILE_NAME,
                                 lambda rgb: rgb[1] > 100 and rgb[2] > 100)
        elif step == "confirm-save":
            driver.click(441, 513)
            wait_map(driver, vision, path)
            if not save.is_file() or save.stat().st_size == 0:
                raise ProtocolError("confirmed original save did not produce a file")
            screen = "map"
        elif step == "hold-all-ready-human-units":
            reference.timing.hold_units(driver)
        elif step == "open-load":
            reference.base.raw_key(driver, "ctrl+l")
            wait_text(driver, vision, path, TITLE_BOX, "LOAD")
            wait_contrasted_text(driver, vision, path, (378, 229, 460, 248), FILE_NAME,
                                 lambda rgb: max(rgb) < 95)
            screen = "load"
        elif step == "select-save":
            driver.click(425, 240)
            driver.click(445, 512)
            wait_text(driver, vision, path, (375, 260, 655, 282), "DIFFICULTY LEVEL: CITIZEN")
            wait_contrasted_text(driver, vision, path, (510, 308, 648, 330), "MISSION YEAR 2101",
                                 lambda rgb: rgb[1] > 100 and rgb[2] > 100)
            screen = "load-summary"
        elif step == "confirm-load":
            driver.click(356, 470)
            wait_map(driver, vision, path)
            screen = "map"
        elif step != "snapshot":
            raise ProtocolError(f"unknown original Save/Load action: {step}")
        raw = reference.stable(driver, vision, path, TIMEOUT, initial["turn"])
        state = identities.state(raw, "economy-research-v1")
        for unit, observed in zip(state["units"], raw["units"], strict=True):
            unit.update(native_order=observed["order_code"], movement_spent=observed["movement_spent"],
                        native_damage=observed["damage"], native_work=observed["work"])
        state["persistence"] = {"screen": screen, "save_present": save.is_file()}
        points.append({"id": action["id"], "after_action": action["id"], "state": state})
    return {"checkpoints": points}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Save/Load scenario")
    case = request["cases"][0]
    adapter_fingerprint = hashlib.sha256(
        Path(__file__).read_bytes() + reference.fingerprint().encode()
    ).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original Save/Load artifacts: {artifacts}", file=sys.stderr, flush=True)
    observer = reference.base.FactionVision()
    vision = reference.transport.base.ContextVision()
    try:
        driver = reference.transport.base.ContextDriver(args.assets, args.wine, artifacts)
        try:
            output = capture(driver, observer, vision, case, artifacts)
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        observer.vision.close()
        vision.vision.close()

    write_response(dict(metadata, adapter_sha256=adapter_fingerprint, contract="save-load-v1",
                        map_sha256=hashlib.sha256(reference.base.arid_map()).hexdigest(),
                        observation="Rendered dialog checkpoints and read-only all-player world snapshots"), [
        {"id": case["id"], "status": "ok", "output": output}
    ])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Save/Load trace failed: {error}", file=sys.stderr)
        sys.exit(1)
