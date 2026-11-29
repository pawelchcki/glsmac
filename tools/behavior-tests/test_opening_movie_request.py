"""Check the original opening movie lookup and its disabled comparison."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry
from ui import opening_movie_request_original as recorder


UI = Path(__file__).with_name("ui")
RECORD = UI / "observations/smacx-gog-2.0-opening-movie-request.json"


class OpeningMovieRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        suite = read_json(recorder.CASES)
        cls.outputs = validate_observations(cls.record, suite)
        cls.enabled = cls.outputs["original-opening-movie-enabled"]
        cls.disabled = cls.outputs["original-opening-movie-disabled"]

    def test_original_lookup_and_same_thread_runtime_failure_are_ordered(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], recorder.ALGORITHM)
        self.assertEqual(reference["adapter_sha256"], recorder.fingerprint())
        self.assertEqual(self.enabled["trace"], [
            {"id": "opening-file-lookup", "path": recorder.MOVIE, "api": "FindFirstFileExW"},
            {"id": "opening-file-found", "path": recorder.MOVIE, "api": "FindNextFileW"},
            {"id": "opening-runtime-fault", "origin": "wine", "kind": "unhandled-page-fault", "access": "read"},
        ])

    def test_disabled_original_reaches_the_located_title_controls(self):
        point, = self.disabled["trace"]
        self.assertEqual(point["opening_file_lookup_count"], 0)
        self.assertEqual(point["surface"]["selected"], ["START GAME"])
        rows = point["locations"]["elements"]
        self.assertEqual([row["label"] for row in rows], point["surface"]["entries"])
        self.assertEqual(len(rows), 7)
        self.assertEqual([row["label"] for row in rows if row["selected"]], ["START GAME"])
        indexed = list(walk_geometry(self.disabled, ("rectangle",)))
        self.assertEqual(len(indexed), 7)
        self.assertTrue(any((label, step, space, bounds) == (
            "START GAME", "title-menu-without-lookup", VIEWPORT_SPACE, [777, 282, 894, 294])
                            for _, _, label, step, space, bounds in indexed))

    def test_observer_ignores_other_paths_and_unrelated_faults(self):
        lines = [
            r'1.000:0001:trace:file:FindFirstFileExW L"Z:\\private\\game\\movies\\openingx.wve"',
            '1.001:9999:trace:file:FindNextFileW returning L"openingx.wve"',
            '1.002:0001:trace:file:FindNextFileW returning L"openingx.wve"',
            'wine: Unhandled page fault on read access to placeholder (thread 9999)',
        ]
        self.assertEqual([point["id"] for point in recorder.startup_events(lines)],
                         ["opening-file-lookup", "opening-file-found"])
        self.assertEqual(recorder.startup_events([lines[0].replace(r"\\game", r"\\elsewhere"), *lines[1:]]), [])
