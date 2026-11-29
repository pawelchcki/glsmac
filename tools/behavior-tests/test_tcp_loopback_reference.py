import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import walk_rectangles
from ui import tcp_loopback_original as tcp
from ui.spatial import VIEWPORT_SPACE


class TcpLoopbackReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(tcp.CASES)
        cls.record = read_json(tcp.UI / "observations/smacx-gog-2.0-tcp-loopback.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.points = {point["id"]: point for point in cls.output["checkpoints"]}

    def test_two_fresh_pinned_pairs_and_isolated_network(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["contract"], tcp.ALGORITHM)
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(reference["adapter_sha256"], tcp.fingerprint())
        self.assertEqual(self.output["network"], {
            "addresses": ["127.0.0.1/8", "::1/128"],
            "hostname": "localhost",
            "interfaces": ["lo"],
            "main_routes": {"ipv4": [], "ipv6": []},
        })
        self.assertEqual(self.output["participants"], {
            "separate_game_copies": True, "separate_wine_prefixes": True,
            "separate_displays": True, "host_ran_during_join": True,
        })
        self.assertEqual(list(self.points), [
            "host-title", "host-transport", "host-host-or-join", "host-form",
            "host-game-name-entered", "host-player-name-entered", "host-returned-title",
            "join-title", "join-transport", "join-host-or-join", "join-role-selected",
            "join-form", "join-name-entered", "join-game-not-found", "join-after-try-again",
            "join-returned-title",
        ])

    def test_existing_original_controls_are_an_exact_prefix(self):
        prior, = read_json(tcp.PREFIX)["observations"]
        old = prior["output"]["checkpoints"]
        for phase, ordinal in {
            "host-title": 0, "host-transport": 1, "host-host-or-join": 3, "host-returned-title": 5,
            "join-title": 0, "join-transport": 1, "join-host-or-join": 3,
            "join-role-selected": 4, "join-returned-title": 5,
        }.items():
            with self.subTest(checkpoint=phase):
                self.assertEqual({k: v for k, v in self.points[phase].items() if k != "id"}, old[ordinal])

    def test_host_and_join_inputs_paint_values_and_move_focus(self):
        expected = {
            "host-form": ([None, None], []),
            "host-game-name-entered": (["Trace Session", None], ["game-name"]),
            "host-player-name-entered": (["Trace Session", "Trace Host"], ["player-name"]),
            "join-form": ([None], []),
            "join-name-entered": (["Trace Guest"], ["player-name"]),
        }
        for phase, (values, focused) in expected.items():
            with self.subTest(checkpoint=phase):
                surface = self.points[phase]["surface"]
                labels = ["ENTER GAME NAME:", "ENTER YOUR NAME:"] if phase.startswith("host") else ["ENTER YOUR NAME:"]
                fields = surface["fields"]
                self.assertEqual([field["label"] for field in fields], labels)
                self.assertEqual([field["value"] for field in fields], values)
                self.assertEqual([field["id"] for field in fields if "focus_caret_bounds" in field], focused)
                self.assertEqual([button["label"] for button in surface["buttons"]], ["OK", "CANCEL"])
        for role in ("host", "join"):
            for field in self.points[f"{role}-form"]["surface"]["fields"]:
                x, y = self.case["input"][role][field["id"].replace("-", "_") + "_field"]
                left, top, right, bottom = field["bounds"]
                self.assertTrue(left <= x < right and top <= y < bottom)
        host_fields = self.points["host-player-name-entered"]["surface"]["fields"]
        self.assertEqual(host_fields[0]["value_bounds"],
                         self.points["host-game-name-entered"]["surface"]["fields"][0]["value_bounds"])

    def test_measured_controls_are_inside_their_painted_surfaces(self):
        def inside(inner, outer):
            self.assertTrue(outer[0] <= inner[0] < inner[2] <= outer[2])
            self.assertTrue(outer[1] <= inner[1] < inner[3] <= outer[3])

        envelopes = {"host-form": [261, 315, 763, 452], "join-form": [261, 327, 763, 441],
                     "game-not-found": [261, 333, 763, 435]}
        for phase, point in self.points.items():
            surface = point.get("surface")
            if surface is None:
                continue
            with self.subTest(checkpoint=phase):
                self.assertEqual(surface["space"], VIEWPORT_SPACE)
                self.assertEqual(surface["size"], [1024, 768])
                window = surface["window_bounds"]
                self.assertEqual(window, envelopes[surface["kind"]])
                inside(surface["caption_bounds"], window)
                for button in surface["buttons"]:
                    inside(button["bounds"], window)
                    inside(button["label_bounds"], button["bounds"])
                if "message" in surface:
                    inside(surface["message"]["bounds"], window)
                else:
                    pane = surface["field_pane"]
                    inside(pane, window)
                    for field in surface["fields"]:
                        inside(field["bounds"], pane)
                        inside(field["label_bounds"], pane)
                        marker = "blank_marker_bounds" if field["value"] is None else "value_bounds"
                        inside(field[marker], field["bounds"])
                        if "focus_caret_bounds" in field:
                            inside(field["focus_caret_bounds"], field["bounds"])

    def test_every_new_rectangle_is_indexable_in_viewport_space(self):
        found = [
            row for phase in self.points.values() if "surface" in phase
            for row in walk_rectangles(phase["surface"])
        ]
        self.assertEqual(len(found), 76)
        self.assertTrue(all(row[3] == VIEWPORT_SPACE for row in found))

    def test_wine_host_error_and_both_join_enumeration_failures(self):
        self.assertEqual(self.output["wine_provider"], {
            "provider": "Internet TCP/IP Connection For DirectPlay",
            "module": "dpwsockx.dll",
            "host": [tcp.HOST_STUB, tcp.HOST_ERROR],
            "join": [{"operation": "DP_IF_EnumSessions",
                      "result": "DPWSCB_EnumSessions sendto() failed"}] * 2,
        })
        first = self.points["join-game-not-found"]["surface"]
        self.assertEqual(first, self.points["join-after-try-again"]["surface"])
        self.assertEqual(first["caption"], "GAME NOT FOUND")
        self.assertEqual(first["message"]["label"], "NO GAME WAS FOUND.")
        self.assertEqual([button["label"] for button in first["buttons"]], ["TRY AGAIN", "OK"])
        self.assertEqual(first["fields"], [])
        for phase in ("host-returned-title", "join-returned-title"):
            self.assertEqual(self.points[phase]["state"]["selected"], ["MULTIPLAYER"])
