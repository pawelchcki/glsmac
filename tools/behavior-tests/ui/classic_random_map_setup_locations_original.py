#!/usr/bin/env python3
"""Capture the classic original random-map size and difficulty menus."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_menu_locations_original as classic
from ui import drivers, spatial, vision


CASES = Path(__file__).with_name("cases") / "classic-random-map-setup-locations.json"
FULL = classic.MAIN_CENTERS
STEPS = (
    ("main", None, FULL, "START GAME", 0),
    ("map-type", "Enter", FULL[2:], "MAKE RANDOM MAP", 0),
    ("size-default", "Enter", FULL[1:], "TINY PLANET", 2),
    ("size-large-focused", "ArrowDown", FULL[1:], "TINY PLANET", 3),
    ("size-standard-focused", "ArrowUp", FULL[1:], "TINY PLANET", 2),
    ("difficulty-default", "Enter", FULL[1:], "CITIZEN", 0),
    ("difficulty-specialist-focused", "ArrowDown", FULL[1:], "CITIZEN", 1),
    ("difficulty-citizen-focused", "ArrowUp", FULL[1:], "CITIZEN", 0),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared classic random-map setup case")
    case, = request["cases"]
    if case["input"]["keys"] != [key for _, key, *_ in STEPS if key]:
        raise ProtocolError("classic random-map setup input does not match the recorder route")
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private classic setup captures: {artifacts}", file=sys.stderr, flush=True)
    source_files = (Path(__file__), *(Path(module.__file__) for module in (classic, drivers, spatial, vision)))
    fingerprint = hashlib.sha256(b"".join(source.read_bytes() for source in source_files)).hexdigest()
    ocr = vision.MenuVision()
    try:
        driver = classic.ClassicDriver(args.assets, args.wine, artifacts)
        try:
            driver.start()
            trace = []
            for identity, key, centers, first, focus in STEPS:
                if key:
                    driver.key(key)
                frame = classic.settled(driver, ocr, artifacts / f"{identity}.png", centers, first, focus)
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
