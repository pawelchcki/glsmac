#!/usr/bin/env python3
"""Trace original DirectPlay Host and Join with loopback as the sole interface."""

import argparse
from contextlib import ExitStack
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import multiplayer_locations_original as locations
from ui import multiplayer_setup_original as setup
from ui import spatial
from ui import title_credits_original as title
from ui.drivers import OriginalDriver
from ui.vision import MenuVision, VisionError, consensus


UI = Path(__file__).resolve().parent
CASES = UI / "cases/tcp-loopback.json"
PREFIX = UI / "observations/smacx-gog-2.0-multiplayer-locations.json"
ALGORITHM = "ui.tcp_loopback.v1"
BLUE = (92, 124, 188)
BLACK = (0, 0, 0)
ENTRY_BLUE = (120, 164, 212)
EMPTY_MARKER = (100, 81, 63)
INNER_FRAME = (49, 78, 44)
PANEL_STRIPE = (12, 12, 16)

# Search regions in the unscaled original viewport. Output bounds come from paint.
FORMS = {
    "host-form": {
        "caption": "HOST MULTIPLAYER GAME",
        "frame_search": (240, 306, 785, 464),
        "caption_search": (263, 319, 760, 343),
        "body_search": (266, 348, 758, 409),
        "fields": (("game-name", "ENTER GAME NAME:", (269, 353, 403, 374), 354),
                   ("player-name", "ENTER YOUR NAME:", (269, 377, 398, 397), 377)),
        "buttons": (("OK", 425), ("CANCEL", 425)),
    },
    "join-form": {
        "caption": "JOIN MULTIPLAYER GAME",
        "frame_search": (240, 318, 785, 451),
        "caption_search": (263, 332, 760, 355),
        "body_search": (266, 360, 758, 396),
        "fields": (("player-name", "ENTER YOUR NAME:", (269, 366, 394, 389), 366),),
        "buttons": (("OK", 414), ("CANCEL", 414)),
    },
    "game-not-found": {
        "caption": "GAME NOT FOUND",
        "frame_search": (240, 323, 785, 445),
        "caption_search": (263, 337, 760, 360),
        "message": ("NO GAME WAS FOUND.", (269, 363, 750, 393)),
        "fields": (),
        "buttons": (("TRY AGAIN", 409), ("OK", 409)),
    },
}
PROVIDER = 'L"Internet TCP/IP Connection For DirectPlay"'
PROVIDER_MODULE = 'DP_LoadSP Loading dpwsockx.dll'
HOST_STUB = "DPWSCB_Open session creation is not yet supported"
HOST_ERROR = "DP_SecureOpen Unable to open session: DPERR_UNSUPPORTED"
JOIN_ENUM = "trace:dplay:DP_IF_EnumSessions "
JOIN_ERROR = "err:dplay:DPWSCB_EnumSessions sendto() failed"


def fingerprint():
    sources = (Path(__file__), CASES, PREFIX, Path(landing.__file__), Path(locations.__file__),
               Path(setup.__file__), Path(spatial.__file__), Path(title.__file__))
    digest = sha256(setup.adapter_fingerprint().encode("ascii"))
    for path in sources:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def network_state(expected):
    def ip(*args):
        return json.loads(subprocess.check_output(["ip", "-j", *args], text=True, timeout=10))

    interfaces = ip("addr", "show")
    if (len(interfaces) != 1 or interfaces[0]["ifname"] != "lo"
            or not {"LOOPBACK", "UP"} <= set(interfaces[0]["flags"])):
        raise ProtocolError("original TCP/IP capture requires only the live loopback interface")
    addresses = sorted(f"{entry['local']}/{entry['prefixlen']}" for entry in interfaces[0]["addr_info"])
    if (addresses != sorted([expected["ipv4_cidr"], expected["ipv6_cidr"]])
            or socket.gethostname() != expected["hostname"]):
        raise ProtocolError("original TCP/IP namespace has unexpected addresses or hostname")
    for family in ("-4", "-6"):
        if ip(family, "route", "show", "table", "main"):
            raise ProtocolError("original TCP/IP capture requires an empty main routing table")
    return {"interfaces": ["lo"], "addresses": addresses, "hostname": socket.gethostname(),
            "main_routes": {"ipv4": [], "ipv6": []}}


def colored_bounds(image, area, color):
    return spatial.measure_bounds(image, area, lambda pixel: pixel == color)


def glyph(image, vision, area, color, expected):
    crop = image.crop(area)
    mask = vision.Image.new("L", crop.size)
    mask.putdata([0 if pixel == color else 255 for pixel in crop.getdata()])
    ink = mask.point(lambda value: 255 - value).getbbox()
    if ink is None:
        raise VisionError(f"no rendered glyph for {expected}")
    padded = vision.ImageOps.expand(mask.crop(ink), 8, 255)
    readings = [vision.text(padded.resize((padded.width * scale, padded.height * scale),
                                          vision.Image.Resampling.LANCZOS))
                for scale in (2, 3, 4)]
    if consensus(readings) != expected:
        raise VisionError(f"expected {expected}, read {readings}")
    return [value + area[index % 2] for index, value in enumerate(ink)]


def entry(image, vision, config, value, expected_focus):
    identity, label_text, label_area, top = config
    label = glyph(image, vision, label_area, ENTRY_BLUE, label_text)
    pixels = image.load()
    # The text-entry surface is the contiguous dark inset to the right of the
    # label. Its end is before the narrow right bevel.
    stripe_rows = [y for y in (top, top + 1) if pixels[label[2], y] == PANEL_STRIPE]
    if len(stripe_rows) != 1:
        raise VisionError("could not locate the original text-entry panel stripe")
    scan_y, = stripe_rows
    left, right = label[2], 742
    while pixels[left, scan_y] not in (BLACK, EMPTY_MARKER, ENTRY_BLUE):
        left += 1
        if left >= right:
            raise VisionError("could not locate the original text-entry inset")
    while pixels[right, scan_y] == BLACK:
        right += 1
        if right >= 755:
            raise VisionError("text-entry inset reached its search limit")
    bottom = top + 20
    if any(pixels[742, y] != BLACK for y in range(top, bottom)):
        raise VisionError("could not locate the full dark text-entry surface")
    marker_area = (left, top, left + 15, bottom)
    value_area = (left + 15, top, right, bottom)
    field = {"id": identity, "label": label_text, "label_bounds": label,
             "bounds": [left, top, right, bottom], "value": value}
    if value is None:
        field["blank_marker_bounds"] = colored_bounds(image, marker_area, EMPTY_MARKER)
        if any(pixels[x, y] == ENTRY_BLUE for x in range(value_area[0], right)
               for y in range(top, bottom)):
            raise VisionError("original field expected blank contained painted text")
    else:
        caret = [x for x in range(value_area[0], right)
                 if pixels[x, top] == ENTRY_BLUE and pixels[x, bottom - 1] == ENTRY_BLUE]
        if len(caret) > 1 or (expected_focus and not caret):
            raise VisionError(f"waiting for original caret in the {identity} field")
        # The caret can overlap the rightmost glyph. Bound the verified glyph
        # rows from the stock font and retain only its rightmost possible stroke.
        content = image.copy()
        if caret:
            x = caret[0]
            if all(pixels[x - 1, y] != ENTRY_BLUE for y in range(top + 4, top + 16)):
                for y in range(top, bottom):
                    content.putpixel((x, y), BLACK)
            else:
                for y in range(top, bottom):
                    if y not in range(top + 4, top + 16) or pixels[x - 1, y] != ENTRY_BLUE:
                        content.putpixel((x, y), BLACK)
        field["value_bounds"] = glyph(content, vision, (value_area[0], top + 4, right, top + 16),
                                       ENTRY_BLUE, value.upper())
        if expected_focus:
            field["focus_caret_bounds"] = [caret[0], top, caret[0] + 1, bottom]
    return field


def surface(image, vision, kind, values, focus):
    profile = FORMS[kind]
    caption = profile["caption"]
    data = {"kind": kind, "caption": caption,
            "window_bounds": spatial.measure_modal_outline(image, profile["frame_search"]),
            "caption_bounds": glyph(image, vision, profile["caption_search"], BLUE, caption),
            "buttons": [], "fields": []}
    if "body_search" in profile:
        data["field_pane"] = colored_bounds(image, profile["body_search"], INNER_FRAME)
        data["fields"] = [
            entry(image, vision, spec, values[spec[0]], focus == spec[0]) for spec in profile["fields"]
        ]
    if "message" in profile:
        message, area = profile["message"]
        data["message"] = {"label": message, "bounds": glyph(image, vision, area, BLUE, message)}
    for (label, center_y), (left, right) in zip(profile["buttons"], ((267, 512), (512, 757)), strict=True):
        bounds = locations.measure_filled_control(image, left, right, center_y, (center_y - 14, center_y + 14))
        center = (left + right) // 2
        ink = glyph(image, vision, (center - 72, bounds[1], center + 72, bounds[3]), BLACK, label)
        data["buttons"].append({"label": label, "bounds": bounds, "label_bounds": ink})
    return data


def center(bounds):
    left, top, right, bottom = bounds
    return ((left + right) // 2, (top + bottom) // 2)


def capture(args, inputs, directory):
    network = network_state(inputs["network"])
    prior, = read_json(PREFIX)["observations"]
    prefix = prior["output"]["checkpoints"]
    trace = []

    with ExitStack() as close:
        vision = MenuVision()
        close.callback(vision.close)

        def start(role):
            folder = directory / role
            folder.mkdir()
            with Path(os.environ.get("GLSMAC_CONTEXT_BOOTSTRAP_LOCK",
                                     "/tmp/wasmsmac-original-tracing-bootstrap.lock")).open("a+b") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                driver = OriginalDriver(args.assets, args.wine, folder)
            close.callback(driver.close)
            if driver.metadata["engine_version"] != "wine-11.20":
                raise ProtocolError("the original TCP/IP diagnostic requires pinned Wine 11.20")
            driver.env["WINEDEBUG"] = "-all,+dplay"
            driver.reset()
            return driver, folder

        def old(role, driver, folder, checkpoint, ordinal, selected=None):
            path = folder / f"{checkpoint}.png"
            if selected is None:
                state, buttons = setup.settle(driver, vision, path, 20)
                observation = {"state": state, "locations": locations.locate(vision, path, state)}
            else:
                title_data, controls = title.title(driver, vision, path, selected)
                buttons = {row["text"]: (row["x"], row["y"]) for row in controls}
                observation = {"state": title_data["surface"], "locations": title_data["locations"]}
            if observation != prefix[ordinal]:
                raise ProtocolError(f"{role} {checkpoint} diverged from the accepted multiplayer prefix")
            trace.append({"id": f"{role}-{checkpoint}", **observation})
            return buttons

        def begin(role):
            driver, folder = start(role)
            buttons = old(role, driver, folder, "title", 0, "START GAME")
            driver.click(*buttons["MULTIPLAYER"])
            buttons = old(role, driver, folder, "transport", 1)
            driver.click(*buttons["OK"])
            buttons = old(role, driver, folder, "host-or-join", 3)
            if role == "join":
                driver.click(*buttons["JOIN"])
                buttons = old(role, driver, folder, "role-selected", 4)
            driver.click(*buttons["OK"])
            return driver, folder

        def form(role, driver, folder, checkpoint, kind, values, focus=None):
            data = landing.settled(driver, vision, folder / f"{checkpoint}.png",
                                   lambda image: surface(image, vision, kind, values, focus))
            trace.append({"id": f"{role}-{checkpoint}", "surface": data})
            return {button["label"]: center(button["bounds"]) for button in data["buttons"]}

        def enter(driver, point, value):
            driver.click(*point)
            subprocess.run(["xdotool", "type", "--clearmodifiers", "--delay", "80", "--", value],
                           env=driver.env, check=True, timeout=10)

        host, host_folder = begin("host")
        form("host", host, host_folder, "form", "host-form", {"game-name": None, "player-name": None})
        host_game = inputs["host"]["game_name"]
        host_name = inputs["host"]["player_name"]
        enter(host, inputs["host"]["game_name_field"], host_game)
        form("host", host, host_folder, "game-name-entered", "host-form",
             {"game-name": host_game, "player-name": None}, "game-name")
        enter(host, inputs["host"]["player_name_field"], host_name)
        buttons = form("host", host, host_folder, "player-name-entered", "host-form",
                       {"game-name": host_game, "player-name": host_name}, "player-name")
        host.click(*buttons["OK"])
        old("host", host, host_folder, "returned-title", 5, "MULTIPLAYER")
        host_log = (host_folder / "original-driver.log").read_text(errors="replace")
        if not (0 <= host_log.find(PROVIDER_MODULE) < host_log.find(PROVIDER)
                < host_log.find(HOST_STUB) < host_log.find(HOST_ERROR)):
            raise ProtocolError("original Host returned without the expected DirectPlay diagnostic")

        join, join_folder = begin("join")
        shared_runtime = any(host.env[key] == join.env[key] for key in ("WINEPREFIX", "DISPLAY"))
        if host.process.poll() is not None or host.work == join.work or shared_runtime:
            raise ProtocolError("original participants were not independent live game copies")
        if host.metadata != join.metadata:
            raise ProtocolError("original participants did not use the same pinned game and dataset")
        form("join", join, join_folder, "form", "join-form", {"player-name": None})
        join_name = inputs["join"]["player_name"]
        enter(join, inputs["join"]["player_name_field"], join_name)
        buttons = form("join", join, join_folder, "name-entered", "join-form",
                       {"player-name": join_name}, "player-name")
        join.click(*buttons["OK"])
        buttons = form("join", join, join_folder, "game-not-found", "game-not-found", {})
        join_log = join_folder / "original-driver.log"
        before = join_log.read_text(errors="replace")
        if before.count(JOIN_ENUM) != 1 or before.count(JOIN_ERROR) != 1:
            raise ProtocolError("first original Join did not produce one provider enumeration failure")
        join.click(*buttons["TRY AGAIN"])
        buttons = form("join", join, join_folder, "after-try-again", "game-not-found", {})
        after = join_log.read_text(errors="replace")
        if after.count(JOIN_ENUM) != 2 or after.count(JOIN_ERROR) != 2:
            raise ProtocolError("Try Again did not produce a second provider enumeration failure")
        join.click(*buttons["OK"])
        old("join", join, join_folder, "returned-title", 5, "MULTIPLAYER")
        if host.process.poll() is not None or network_state(inputs["network"]) != network:
            raise ProtocolError("original TCP/IP participants or network changed during the trace")

        metadata = dict(host.metadata, contract=ALGORITHM, adapter_sha256=fingerprint(),
                        ocr_version=vision.version, ocr_model_sha256=vision.model_sha256,
                        viewport=[1024, 768])
    return metadata, {"network": network, "checkpoints": trace,
                      "participants": {"separate_game_copies": True, "separate_wine_prefixes": True,
                                       "separate_displays": True, "host_ran_during_join": True},
                      "wine_provider": {"provider": "Internet TCP/IP Connection For DirectPlay",
                                        "module": "dpwsockx.dll",
                                        "host": [HOST_STUB, HOST_ERROR],
                                        "join": [{"operation": "DP_IF_EnumSessions",
                                                  "result": "DPWSCB_EnumSessions sendto() failed"}] * 2}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original TCP/IP loopback scenario")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original TCP/IP captures: {directory}", file=sys.stderr, flush=True)
    metadata, output = capture(args, case["input"], directory)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original TCP/IP loopback trace failed: {error}")
