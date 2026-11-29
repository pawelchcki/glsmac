#!/usr/bin/env python3
"""Read both original registered Datalinks content and lower-HUD control trees."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import datalinks_crossrefs_original as crossrefs
from ui import datalinks_locations_original as paint
from ui import lower_hud_widget_tree_original as lower_hud
from ui import native_widget_tree as registry


UI = Path(__file__).resolve().parent
CASES = UI / "cases/datalinks-widget-tree.json"
DOCUMENT = UI / "datalinks-widget-tree.md"
BASE_EVIDENCE = UI / "observations/smacx-gog-2.0-datalinks-locations.json"
ALGORITHM = "ui.datalinks_widget_tree.v1"
NATIVE_PROJECTION = "original-datalinks-registry-projection"
FIRST_CATEGORY = 0x2A3C
CONTROL_REFERENCE = 0x009B663C
MODAL_STATE = 0x009B7AE4
SELECTED = 0xA18
BUTTON = lower_hud.FLAT_BUTTON_CLASS
SCROLL = 0x00669D58
DIRECT_MEMBERS = {
    0: ("datalinks", "content-window", 0x0066AF84),
    0xDEFC: ("back", "flat-button", BUTTON),
    0xEA48: ("exit", "flat-button", BUTTON),
    0xF670: ("library", "list-window", 0x0067041C),
    0x10514: ("article", "text-window", 0x0066ADC8),
    0x15C54: ("quote", "text-window", 0x0066ADC8),
}
WINDOWS_WITH_SCROLLERS = {"library", "article", "quote"}


def fingerprint():
    digest = sha256(crossrefs.fingerprint().encode() + lower_hud.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, BASE_EVIDENCE, Path(registry.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def categories(root):
    slots = [(0, row) for row in range(8)] + [(1, row) for row in reversed(range(8))]
    return {root + FIRST_CATEGORY + index * lower_hud.FLAT_BUTTON_SIZE: (f"category-{column}-{row}", column, row)
            for index, (column, row) in enumerate(slots)}


def read_registries(driver):
    memory = original.NativeMemory(driver)
    try:
        root = memory.address(crossrefs.DATALINKS)
        hud_root = memory.address(lower_hud.HUD_ROOT)
        category_slots = categories(root)
        fields = {}
        for address, (name, column, row) in category_slots.items():
            if memory.word(address) != memory.address(BUTTON) or memory.word(address + registry.WIN_PARENT) != hud_root:
                raise ProtocolError("Original Datalinks category lost its registered lower-HUD owner")
            selected = memory.word(address + SELECTED)
            if selected not in (0, 1):
                raise ProtocolError("Invalid original Datalinks native category selection")
            fields[name] = {"column": column, "row": row, "selected": bool(selected)}

        def identify(address, parent, index):
            actual = memory.word(address)
            member = DIRECT_MEMBERS.get(address - root)
            if member:
                identity, role, expected = member
                if actual != memory.address(expected):
                    raise ProtocolError(f"Original Datalinks member {identity} changed class")
                return identity, role
            if parent in WINDOWS_WITH_SCROLLERS and index == 0 and actual == memory.address(SCROLL):
                return f"{parent}-scroll", "scrollbar"
            if parent in {f"{window}-scroll" for window in WINDOWS_WITH_SCROLLERS}:
                if actual == memory.address(BUTTON) and index in (0, 1):
                    return f"{parent}-{'down' if index == 0 else 'up'}", "flat-button"
            if parent == "datalinks" and actual == memory.address(BUTTON):
                return f"technology-link-{index}", "technology-link"
            raise ProtocolError(f"Unexpected original Datalinks child at {parent}/{index}")

        content = registry.collect(memory, root, identify)
        for node in content:
            node["registry_bounds"] = node.pop("viewport_bounds")
        reference = category_slots.get(memory.image_word(CONTROL_REFERENCE))
        modal = memory.image_word(MODAL_STATE)
    finally:
        memory.close()
    identities = {address: (name, "datalinks-category-button") for address, (name, _, _) in category_slots.items()}
    hud = lower_hud.read_tree(driver, identities)
    for node in hud:
        if node["id"] in fields:
            node.update(fields[node["id"]])
    return {"content": {"coordinate_space": NATIVE_PROJECTION, "widgets": content}, "lower_hud_widgets": hud,
            "native_category_control_reference": reference[0] if reference else None, "modal_state": modal}


def compare_geometry(readings, display):
    opened = display is not None
    widgets = readings["content"]["widgets"]
    if readings["modal_state"] != int(opened) or widgets[0]["subtree_visible"] != opened:
        raise ProtocolError("Original Datalinks content mount disagrees with the visible screen")
    hud = {widget["id"]: widget for widget in readings["lower_hud_widgets"] if "column" in widget}
    visible = {name: row for name, row in hud.items() if row["subtree_visible"]}
    if not opened:
        if visible:
            raise ProtocolError("Original Datalinks category remains visible over the closed map")
        return
    for button in display["category_controls"]:
        name = f"category-{button['column']}-{button['row']}"
        if name not in visible:
            raise ProtocolError(f"Painted original Datalinks category is missing from the lower HUD: {name}")
        child = visible[name]
        if child["viewport_bounds"] != button["bounds"] or child["selected"] != button["selected"]:
            raise ProtocolError(f"Original Datalinks native category and paint disagree at {name}")
        child["label"] = button["label"]
    if len(visible) != len(display["category_controls"]):
        raise ProtocolError("Extra visible original Datalinks category control")

    nodes = {widget["id"]: widget for widget in widgets if widget["subtree_visible"]}
    for name in ("back", "exit"):
        if nodes[name]["registry_bounds"] != display["footer"][name]["bounds"]:
            raise ProtocolError(f"Original Datalinks {name} button differs from its painted rectangle")
    links = sorted(row["registry_bounds"] for row in nodes.values() if row["kind"] == "technology-link")
    graph = display["article"]["graph"]
    expected_links = sorted(graph["left_controls"] + graph["right_controls"]) if graph else []
    if links != expected_links:
        raise ProtocolError("Original Datalinks technology-link registration and paint differ")


def capture(case, args, directory, source_case, previous):
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        world = original.setup(driver, observer, vision, directory, case["input"]["seed"])
        if world != previous["world"]:
            raise ProtocolError("Original Datalinks actor fixture differs from the accepted observation")
        trace = []
        for step, prior_point in zip(source_case["input"]["steps"], previous["trace"], strict=True):
            name = step["id"]
            for xy in step.get("clicks", []):
                driver.click(*xy)
            display = paint.settled(driver, vision, directory / f"{name}.png", step.get("category"), step.get("article"))
            if name != prior_point["id"] or display != prior_point["panel"] or original.native(driver) != world:
                raise ProtocolError(f"Original Datalinks geometry or all-player world differs at {name}")
            readings = read_registries(driver)
            time.sleep(.25)
            if readings != read_registries(driver):
                raise ProtocolError(f"Unsettled original Datalinks registries at {name}")
            compare_geometry(readings, display)
            point = {"id": name, "registry": readings, "paint": display, "dialog": crossrefs.native_panel(driver)}
            trace.append(point)
            (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        if [point["id"] for point in trace] != case["input"]["checkpoints"]:
            raise ProtocolError("Unexpected original Datalinks native widget route")
        metadata = dict(driver.metadata, map_sha256=sha256(terrain).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    return metadata, {"space": paint.spatial.VIEWPORT_SPACE, "size": list(paint.SIZE), "world": world, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Datalinks native widget case")
    initial = fingerprint()
    baseline = read_json(paint.CASES)
    previous, = validate_observations(read_json(BASE_EVIDENCE), baseline).values()
    source_case, = baseline["cases"]
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="datalinks-native-tree-", dir=args.artifacts))
    metadata, result = capture(case, args, directory, source_case, previous)
    if fingerprint() != initial:
        raise ProtocolError("Original Datalinks recorder changed during execution")
    write_response(dict(metadata, contract=ALGORITHM, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
