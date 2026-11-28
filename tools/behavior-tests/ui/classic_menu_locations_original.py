#!/usr/bin/env python3
"""Observe painted menu locations in the classic original Alpha Centauri executable."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import drivers, spatial
from ui.vision import MenuVision, VisionError, consensus


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-menu-locations.json"
CLASSIC_SHA256 = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
CLASSIC_SIZE = 3190840
ACTIVE = (176, 212, 235)
INACTIVE = (104, 140, 196)
PLATE = {(17, 50, 79), (16, 55, 82), (17, 57, 84), (17, 63, 87), (17, 66, 88), (17, 68, 89),
         (22, 74, 94), (28, 80, 99), (40, 66, 61), (43, 88, 79), (17, 56, 82), (38, 94, 112), (51, 106, 122)}


class ClassicDriver(drivers.OriginalDriver):
    def __init__(self, assets, wine, artifacts):
        with Path(os.environ.get("GLSMAC_CONTEXT_BOOTSTRAP_LOCK",
                                 artifacts / "wine-bootstrap.lock")).open("a+b") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            super().__init__(assets, wine, artifacts)
        self.executable = self.work / "game/terran.exe"
        if (not self.executable.is_file() or self.executable.stat().st_size != CLASSIC_SIZE or
                hashlib.sha256(self.executable.read_bytes()).hexdigest() != CLASSIC_SHA256):
            self.close()
            raise ProtocolError("unsupported classic original executable fingerprint")
        self.metadata.update(name="smac-classic-original-ui", executable_sha256=CLASSIC_SHA256)

    def start(self):
        (self.executable.parent / "Alpha Centauri.Ini").write_text(
            "[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n"
            "[PREFERENCES]\nForceOldVoxelAlgorithm=1\n"
        )
        self.process = subprocess.Popen([str(self.wine), str(self.executable)],
                                        cwd=self.executable.parent, env=self.env,
                                        stdout=self.log, stderr=self.log)


def masked_text(ocr, image, box, color):
    region = image.crop(box)
    mask = ocr.Image.new("L", region.size)
    mask.putdata([0 if pixel == color else 255 for pixel in region.getdata()])
    readings = []
    for padding, scale in ((3, 3), (5, 3), (7, 2)):
        padded = ocr.ImageOps.expand(mask, padding, fill=255)
        readings.append(ocr.text(padded.resize((padded.width * scale, padded.height * scale),
                                                ocr.Image.Resampling.LANCZOS)))
    return consensus(readings)


def read_menu(ocr, image, centers):
    image = image.convert("RGB")
    if image.size != (1024, 768):
        raise VisionError("classic capture was not at the declared resolution")
    buttons = []
    for center in centers:
        region = (690, center - 10, 965, center + 11)
        glyph = spatial.measure_bounds(image, region, lambda pixel: pixel in (ACTIVE, INACTIVE))
        if glyph[3] - glyph[1] < 8:
            raise VisionError("classic menu row has no visible label")
        selected = image.crop(glyph).getcolors(1024)
        counts = {color: count for count, color in selected} if selected is not None else {}
        normal, active = counts.get(INACTIVE, 0), counts.get(ACTIVE, 0)
        if max(normal, active) < 70 or min(normal, active) > 5:
            raise VisionError("classic menu row has mixed or incomplete label paint")
        label = masked_text(ocr, image, glyph, ACTIVE if active > normal else INACTIVE)
        rows = [y for y in range(center - 23, center + 23) if image.getpixel((960, y)) in PLATE]
        if len(rows) < 25 or rows != list(range(rows[0], rows[-1] + 1)) or center not in rows:
            raise VisionError("classic control fill is incomplete at its right edge")
        plate = spatial.measure_bounds(image, (680, rows[0], 975, rows[-1] + 1), lambda pixel: pixel in PLATE)
        if not (plate[0] <= glyph[0] < glyph[2] <= plate[2] and plate[1] <= glyph[1] < glyph[3] <= plate[3]):
            raise VisionError("classic visible glyphs fall outside the measured control plate")
        buttons.append({"label": label, "selected": active > normal, "glyph_bounds": glyph,
                        "plate_bounds": plate, "glyph_measurement": "palette-glyph-pixels",
                        "plate_measurement": "palette-fill-pixels"})
    if sum(button["selected"] for button in buttons) != 1:
        raise VisionError("classic menu has no unique focused option")
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "buttons": buttons}


def settled(driver, ocr, path, centers, first, selected):
    deadline = time.monotonic() + 45
    previous = None
    last_error = "no screenshot"
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            with ocr.Image.open(path) as screenshot:
                observed = read_menu(ocr, screenshot, centers)
            buttons = observed["buttons"]
            if buttons[0]["label"] != first or not buttons[selected]["selected"]:
                raise VisionError("classic menu is waiting for the declared route or focus")
            if observed == previous:
                return observed
            previous = observed
            last_error = "classic menu geometry has not settled"
        except VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(0.2)
    raise VisionError(f"classic menu observation {path.name} timed out: {last_error}")


MAIN_CENTERS = (288, 363, 438, 513, 588, 663, 738)
STEPS = (
    ("main", None, MAIN_CENTERS, "START GAME", 0),
    ("quick-start-focused", "ArrowDown", MAIN_CENTERS, "START GAME", 1),
    ("start-game-focused", "ArrowUp", MAIN_CENTERS, "START GAME", 0),
    ("map-type", "Enter", MAIN_CENTERS[2:], "MAKE RANDOM MAP", 0),
    ("returned-main", "Escape", MAIN_CENTERS, "START GAME", 0),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared classic menu location case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private classic menu captures: {artifacts}", file=sys.stderr, flush=True)
    sources = (Path(__file__), Path(drivers.__file__), Path(spatial.__file__), DIRECTORY / "vision.py")
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in sources)).hexdigest()
    ocr = MenuVision()
    try:
        driver = ClassicDriver(args.assets, args.wine, artifacts)
        try:
            driver.start()
            trace = []
            for identity, key, centers, first, focus in STEPS:
                if key:
                    driver.key(key)
                frame = settled(driver, ocr, artifacts / f"{identity}.png", centers, first, focus)
                trace.append({"id": identity, "locations": frame})
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    finally:
        ocr.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": {"trace": trace}}])


if __name__ == "__main__":
    main()
