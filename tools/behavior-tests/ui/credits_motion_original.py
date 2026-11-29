"""Measure the original credits heading crossing viewport bands."""

from itertools import groupby
import json
import time

from protocol import ProtocolError


CREDITS_INK = (122, 137, 131)
LOWER_BAND = (515, 601)
UPPER_BAND = (449, 497)


def snapshot(driver, vision, frame):
    driver.snapshot(frame)
    with vision.Image.open(frame) as raw:
        image = raw.convert("RGB")
    if image.size != (1024, 768):
        raise ProtocolError("Original presentation viewport differs from the contract")
    return image


def credits_row(image):
    pixels = image.load()
    rows = [y for y in range(448, 601)
            if sum(pixels[x, y] == CREDITS_INK for x in range(65, 401)) >= 10]
    for _, group in groupby(enumerate(rows), lambda item: item[1] - item[0]):
        band = [y for _, y in group]
        if len(band) != 10:
            continue
        columns = [x for x in range(65, 401) if any(pixels[x, y] == CREDITS_INK for y in band)]
        if columns[0] == 75 and columns[-1] == 380:
            return [columns[0], band[0], columns[-1] + 1, band[-1] + 1]
    return None


def observe(driver, vision, directory, bands=(LOWER_BAND, UPPER_BAND)):
    observations = []
    deadline = time.monotonic() + 20
    for index in range(180):
        if time.monotonic() >= deadline:
            break
        frame = directory / f"credits-motion-{index:02d}.png"
        row = credits_row(snapshot(driver, vision, frame))
        time.sleep(.1)
        if row is None:
            continue
        top, bottom = bands[len(observations)]
        if top <= row[1] < row[3] <= bottom:
            observations.append((frame.name, row))
            if len(observations) == len(bands):
                break
    if len(observations) != len(bands):
        raise ProtocolError("Original credits did not show the heading in the required viewport bands")
    (directory / "credits-motion.json").write_text(json.dumps(observations, indent=2) + "\n")
    paint = {"heading_ink_span": [observations[0][1][0], observations[0][1][2]],
             "heading_band_bounds": [[65, top, 401, bottom] for top, bottom in bands]}
    if len(bands) > 1:
        paint["direction"] = "up"
    return paint
