#!/usr/bin/env python3
"""Measure actual original Alien Crossfire Datalinks at 800×600."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import crossfire_menu_viewport_original as small
from ui import datalinks_crossrefs_original as diagrams
from ui import datalinks_locations_original as paint
from ui import faction_setup_native as faction
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-datalinks-viewport.json"
BASE_LOCATION = UI / "observations/smacx-gog-2.0-datalinks-locations.json"
BASE_DIAGRAM = UI / "observations/smacx-gog-2.0-datalinks-crossrefs.json"
CONTRACT = "ui.crossfire_datalinks_viewport.v1"
BOOT_SEED = Path(original.__file__).with_name("seed_control_win.py")
SIZE = (800, 600)
DARK = {(0, 0, 0)}
BLUE = {(92, 124, 188)}


def fingerprint():
    digest = sha256(small.fingerprint().encode() + diagrams.fingerprint().encode())
    for source in (Path(__file__), CASES, BASE_LOCATION, BASE_DIAGRAM, BOOT_SEED, Path(faction.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def settle(driver, vision, path, read):
    prior = None
    last = None
    deadline = time.monotonic() + 55
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            with vision.Image.open(path) as shot:
                if shot.size != SIZE:
                    raise ProtocolError("Datalinks requires the original unscaled 800×600 display")
                current = read(shot.convert("RGB"))
            if current == prior:
                return current
            prior = current
        except VisionError as error:
            last, prior = error, None
        time.sleep(.25)
    raise ProtocolError(f"Original 800px Datalinks did not settle at {path.stem}: {last}")


def text(image, vision, box, colors, expected=None):
    label, bounds = paint.lab.text_from_palette(image, vision, box, colors, (2, 3, 4))
    if expected is not None and label != expected:
        raise VisionError(f"waiting for {expected}, observed {label}")
    return {"label": label, "bounds": bounds}


def expect(driver, vision, folder, name, box, label, colors=BLUE):
    return settle(driver, vision, folder / f"{name}.png",
                  lambda image: text(image, vision, box, colors, label))


def click(driver, bounds):
    left, top, right, bottom = bounds
    driver.click((left + right) // 2, (top + bottom) // 2)


def sliding(driver, vision, folder, identity, label, selected=False):
    path = folder / f"{identity}.png"

    def read(image):
        state, elements = small.read_sliding(image, vision, path)
        if label not in state["entries"] or (selected and state["selected"] != [label]):
            raise VisionError(f"waiting for original sliding choice {label}")
        return next(element["bounds"] for element in elements if element["label"] == label)

    return settle(driver, vision, path, read)


def apply_seed(driver, folder, seed):
    source = BOOT_SEED.read_text()
    if source.count("(1024,768)") != 1:
        raise ProtocolError("original seed helper client-window guard changed")
    path = folder / "seed_control_800_win.py"
    path.write_text(source.replace("(1024,768)", "(800,600)"))
    receipt = folder / "rng-fixture-input.json"
    runtime = original.transport
    subprocess.run([str(driver.wine), str(runtime.runtime / "pythonw.exe"),
                    runtime.winpath(path), runtime.winpath(receipt), str(seed)],
                   env=driver.env, stdout=driver.log, stderr=driver.log, check=True, timeout=20)
    result = read_json(receipt)
    if result.get("ok") is not True or result.get("readback") != {"crt": seed, "game": seed}:
        raise ProtocolError("original 800px reference PRNG input could not be read back")


def gaian_roster(driver):
    memory = faction.NativeMemory(driver)
    try:
        return faction.FactionControls(memory).roster()
    finally:
        memory.close()


def start_world(driver, vision, folder, seed):
    title = sliding(driver, vision, folder, "start-title", "START GAME", True)
    click(driver, title)
    click(driver, sliding(driver, vision, folder, "start-map-type", "LOAD MAP FILE"))
    expect(driver, vision, folder, "start-map-file", (280, 258, 350, 271), "PLANET.MP", {(13, 23, 36)})
    ok = expect(driver, vision, folder, "start-load-ok", (310, 552, 353, 569), "OK", DARK)
    click(driver, ok["bounds"])
    click(driver, sliding(driver, vision, folder, "start-difficulty", "CITIZEN", True))
    click(driver, sliding(driver, vision, folder, "start-rules", "PLAY WITH STANDARD RULES", True))
    expect(driver, vision, folder, "start-factions", (258, 10, 540, 36), "CHOOSE YOUR FACTIONS")
    driver.click(135, 88)

    def roster(_):
        state = gaian_roster(driver)
        if state["random"] or "GAIA" not in state["items"][0].upper():
            raise VisionError("waiting for original Gaian roster")
        return state

    settle(driver, vision, folder / "start-gaian-roster.png", roster)
    driver.click(525, 147)
    if settle(driver, vision, folder / "start-selected-gaian.png", roster)["selected"] != 0:
        raise ProtocolError("original 800px roster did not select the Gaians")
    driver.key("Enter")
    expect(driver, vision, folder, "start-leader-name", (468, 491, 678, 517), "ENTER YOUR NAME")
    apply_seed(driver, folder, seed)
    driver.key("Enter")
    expect(driver, vision, folder, "start-planetfall", (510, 400, 650, 421), "PLANETFALL!")
    driver.key("Enter")
    def first_base(image):
        prompt = text(image, vision, (243, 92, 556, 116), BLUE)
        if not prompt["label"].endswith("NAME FOR YOUR FIRST BASE."):
            raise VisionError("waiting for the original first base dialog")
        return prompt

    settle(driver, vision, folder / "start-base-name.png", first_base)
    driver.key("Enter")
    close = expect(driver, vision, folder, "start-tutorial-close", (224, 558, 282, 576), "CLOSE", DARK)
    click(driver, close["bounds"])


HUD_TEXT = {(228, 104, 24)}
MENU_TEXT = {(176, 212, 235)}
CONTENT_TEXT = {(116, 156, 56), (184, 192, 96)}
GRAPH_TEXT = CONTENT_TEXT | {(104, 140, 196), (88, 140, 44), (218, 134, 119),
                             (232, 212, 140), (173, 196, 192)}


def dialog_from_menu(driver, vision, folder):
    for name, box, label, colors in (
        ("map-menu-button", (28, 359, 95, 380), "MENU", HUD_TEXT),
        ("map-menu-hq", (5, 200, 32, 217), "HQ", MENU_TEXT),
        ("map-hq-datalinks", (146, 280, 267, 299), "DATALINKS...", MENU_TEXT),
    ):
        item = expect(driver, vision, folder, name, box, label, colors)
        click(driver, item["bounds"])


def read_map(image, vision):
    return {"menu": text(image, vision, (28, 359, 95, 380), HUD_TEXT, "MENU"),
            "turn_complete": text(image, vision, (600, 409, 780, 425), HUD_TEXT, "TURN COMPLETE")}


def button(image, vision, search):
    bounds = paint.paint(image, search, paint.BUTTON)
    left, top, right, bottom = bounds
    glyph = text(image, vision, (left + 4, top + 1, right - 4, bottom - 1), DARK)
    return {"bounds": bounds, "label": glyph["label"], "glyph_bounds": glyph["bounds"]}


def categories(image, vision):
    controls = []
    for column, (left, right) in enumerate(((5, 243), (557, 795))):
        for row in range(8):
            top = 402 + row * 24
            tab = button(image, vision, (left, top, right, top + 24))
            x, y = tab["bounds"][:2]
            controls.append({"column": column, "row": row, **tab,
                             "selected": image.getpixel((x + 2, y + 2)) in paint.SELECTED})
    if sum(control["selected"] for control in controls) != 1:
        raise VisionError("original 800px Datalinks did not paint one selected category")
    return controls


def library_rows(image, vision, native):
    normal = paint.color_bands(image, (31, 32, 207, 322), paint.BLUE_TITLE, gap=1)
    selected = paint.color_bands(image, (31, 32, 207, 322), paint.BUTTON, minimum_width=100)
    spans = [(extent, False) for extent in normal] + [(extent, True) for extent in selected]
    found = []
    for index, (bounds, active) in enumerate(sorted(spans, key=lambda pair: pair[0][1])):
        if active:
            left, top, right, bottom = bounds
            label = text(image, vision, (left + 1, top + 1, right - 1, bottom - 1), DARK)
        else:
            label = text(image, vision, tuple(bounds), paint.BLUE_TITLE)
        found.append({"index": native["top"] + index, "bounds": bounds, "glyph_bounds": label["bounds"],
                      "label": label["label"], "selected": active,
                      "measurement": "painted-highlight" if active else "glyph-pixels"})
    if len(found) != native["visible_rows"] or len(selected) > 1:
        raise VisionError("original 800px painted library rows disagree with the observed list capacity")
    return found


def technology_diagram(image, vision):
    card = paint.paint(image, (416, 65, 592, 312), paint.OUTLINE | diagrams.DIAGRAM_HIGHLIGHT)
    links = {}
    for name, area, connector in (
        ("left", (240, 69, 406, 317), (401, 130, 417, 249)),
        ("right", (604, 69, 769, 317), (592, 169, 610, 213)),
    ):
        nodes = []
        for bound in paint.color_bands(image, area, paint.BUTTON, minimum_width=44):
            x1, y1, x2, y2 = bound
            lines = paint.color_bands(image, (x1 + 2, y1 + 2, x2 - 2, y2 - 2), DARK, gap=1)
            contents = [text(image, vision, tuple(line), DARK) for line in lines]
            labels = [line["label"] for line in contents]
            clipped = any(label.endswith("...") for label in labels)
            if clipped:
                labels = [label.rpartition(" ")[0] if label.endswith("...") else label for label in labels]
            nodes.append({"bounds": bound, "label_lines": labels, "clipped": clipped,
                          "glyph_lines": [line["bounds"] for line in contents]})
        links[name] = {"buttons": nodes,
                       "connector_bounds": paint.paint(image, connector, paint.OUTLINE | diagrams.DIAGRAM_HIGHLIGHT)}
    if [len(links[side]["buttons"]) for side in ("left", "right")] != [2, 1]:
        raise VisionError("original scoped technology diagram has a different visible link count")
    return {"card_bounds": card, "links": links,
            "card_paint_lines": paint.color_bands(image, tuple(card), GRAPH_TEXT, gap=1)}


def read_datalinks(image, vision, native):
    library = {
        "bounds": paint.paint(image, (19, 0, 234, 329), paint.OUTLINE),
        "title": text(image, vision, (28, 7, 204, 29), paint.BLUE_TITLE),
        "rows": library_rows(image, vision, native["list"]),
    }
    for name, area in (("up", (204, 33, 228, 53)), ("thumb", (204, 54, 228, 299)),
                       ("down", (204, 299, 228, 320))):
        library[f"scroll_{name}"] = paint.paint(image, area, paint.SCROLL_PAINT)
    article = {"bounds": paint.paint(image, (233, 0, 781, 329), paint.OUTLINE),
               "title": text(image, vision, (240, 7, 768, 31), paint.BLUE_TITLE),
               "text_lines": [], "diagram": None,
               "quote_lines": paint.color_bands(image, (261, 409, 541, 589), CONTENT_TEXT, gap=1)}
    tabs = categories(image, vision)
    selected, = [tab["label"] for tab in tabs if tab["selected"]]
    if selected != library["title"]["label"]:
        raise VisionError("original 800px category highlight and list title differ")
    if selected == "TECH ADVANCES":
        article["diagram"] = technology_diagram(image, vision)
    else:
        article["text_lines"] = paint.color_bands(image, (241, 33, 770, 323), CONTENT_TEXT, gap=1)
    footer = {"back": button(image, vision, (150, 331, 400, 359)),
              "exit": button(image, vision, (401, 331, 652, 359))}
    if [control["label"] for control in footer.values()] != ["BACK", "EXIT"]:
        raise VisionError("original 800px footer labels are unreadable")
    return {"category_controls": tabs, "library": library, "article": article, "footer": footer}


def step(driver, vision, folder, action, target, before):
    if action == "open":
        dialog_from_menu(driver, vision, folder)
        return
    panel = before["panel"]
    if action == "category":
        bounds, = [item["bounds"] for item in panel["category_controls"] if item["label"] == target]
    elif action == "row":
        bounds, = [item["bounds"] for item in panel["library"]["rows"] if item["label"] == target]
    elif action == "scroll":
        bounds = panel["library"][f"scroll_{target}"]
    elif action == "footer":
        bounds = panel["footer"][target]["bounds"]
    else:
        raise ProtocolError(f"unknown original Datalinks action {action}")
    click(driver, bounds)


def baselines():
    locations, = read_json(BASE_LOCATION)["observations"]
    diagrams, = read_json(BASE_DIAGRAM)["observations"]
    scope = (locations["output"], diagrams["output"])
    if scope[0]["world"] != scope[1]["world"]:
        raise ProtocolError("accepted 1024px Datalinks traces disagree about the opening")
    return scope[0]["world"], {point["id"]: point for trace in scope for point in trace["trace"]}


def observe(driver, vision, image, old):
    native = diagrams.native_panel(driver)
    expected = old["panel"]
    if native["visible"] != (expected is not None) or native.get("list_updating"):
        raise VisionError("waiting for the original small Datalinks open or list state")
    if expected is None:
        return {"native": native, "panel": None, "map_controls": read_map(image, vision)}
    panel = read_datalinks(image, vision, native)
    matched = (panel["library"]["title"]["label"], panel["article"]["title"]["label"])
    if matched != (expected["library"]["title"], expected["article"]["title"]):
        raise VisionError(f"original small Datalinks headings differ from the 1024px route: {matched}")
    keys = ("column", "row", "label", "selected")
    if [[tab[key] for key in keys] for tab in panel["category_controls"]] != [
            [tab[key] for key in keys] for tab in expected["category_controls"]]:
        raise ProtocolError("original 800px Datalinks category labels, order or selection changed")
    if prior_native := old.get("native"):
        if any(native[key] != prior_native[key] for key in ("category", "article", "history")):
            raise ProtocolError("original 800px Datalinks native category, article or history changed")
        if native["list"]["top"] != prior_native["list"]["top"]:
            raise VisionError("waiting for original 800px relative list-top position")
    return {"native": native, "panel": panel}


def capture(args, case, folder):
    settings = case["input"]
    if settings["viewport"] != list(SIZE):
        raise ProtocolError("expected the declared 800px Datalinks fixture")
    expected_world, reference = baselines()
    with ExitStack() as close:
        vision = MenuVision()
        close.callback(vision.close)
        driver = small.start_small(args, folder)
        close.callback(driver.close)
        desktop = small.device(driver)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        small.launch_original(driver, settings["video_mode"])
        start_world(driver, vision, folder, settings["seed"])
        trace = []
        world = None
        for action in settings["steps"]:
            if "action" in action:
                step(driver, vision, folder, action["action"], action.get("target"), trace[-1])
            identity = action["id"]
            checkpoint = settle(driver, vision, folder / f"{identity}.png",
                                lambda image: observe(driver, vision, image, reference[action["reference"]]))
            current_world = original.native(driver)
            if current_world != expected_world:
                raise ProtocolError(f"original 800px Datalinks world differs from the frozen opening at {identity}")
            if world is None:
                world = current_world
            trace.append({"id": identity, **checkpoint})
        if small.device(driver) != desktop:
            raise ProtocolError("the original 800px Datalinks display changed during capture")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                        map_sha256=sha256(terrain).hexdigest(),
                        ocr_version=vision.version, ocr_model_sha256=vision.model_sha256)
        return metadata, {"space": paint.spatial.VIEWPORT_SPACE, "size": list(SIZE),
                          "desktop": desktop, "world": world, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original 800px Datalinks case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-datalinks-800-", dir=args.artifacts))
    print(f"Private original 800px Datalinks artifacts: {folder}", file=sys.stderr, flush=True)
    metadata, output = capture(args, case, folder)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original Crossfire 800px Datalinks failed: {error}")
