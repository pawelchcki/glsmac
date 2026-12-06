"""Asset-free checks for the seven-faction Manifold Nexus map contract."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from combat import trace_runner
from compare import read_json, validate_observations
from economy import economy_social_original
from generate_smax_expansion_nexus import suite, tile
import original
from protocol import ProtocolError, canonical, fingerprint, probe_request
from smax_expansion import nexus_original as nexus


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/smax-expansion-nexus.json"
RECORD = ROOT / "observations/smacx-gog-2.0-smax-expansion-nexus.json"


class NexusTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.results = validate_observations(cls.record, cls.suite)

    def test_generator_schema_and_roster(self):
        for _ in range(2):
            self.assertEqual((json.dumps(suite(), separators=(",", ":"), sort_keys=True) + "\n").encode(),
                             CASES.read_bytes())
        self.assertEqual(len(self.results), 634)
        self.assertEqual(Counter(key.split("-")[0] for key in self.results), {
            "empty": 1, "owner": 99, "mark": 160, "two": 196, "seven": 128, "innate": 50})
        self.assertEqual(len({canonical(c["input"]) for c in self.suite["cases"]}), len(self.results))
        for case in self.suite["cases"]:
            nexus.validate_case(case)
            output = self.results[case["id"]]
            self.assertEqual(set(output), {"factions"})
            self.assertEqual([r["faction"] for r in output["factions"]], list(range(1, 8)))
            for row in output["factions"]:
                self.assertEqual(set(row), {"faction", "has_nexus", "planet", "research"})
                self.assertIs(type(row["has_nexus"]), bool)
                for key in ("faction", "planet", "research"):
                    self.assertIs(type(row[key]), int)

    def test_reference_and_dependencies(self):
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual((ref["contract"], ref["kind"], ref["engine"], ref["engine_version"]),
                         (nexus.ALGORITHM, "original-executable", "unicorn", "2.1.4"))
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual(self.record["suite_sha256"],
                         "577e19438ba33ea30c5fb442c7ebc8d89abb6e683c568741073ceb88dd1786bf")
        self.assertEqual(fingerprint(self.record["observations"]),
                         "1773d9b5545175d2619acd6ec936b323c43a536005b3ebda43d4f0d40674b227")
        self.assertEqual(hashlib.sha256(RECORD.read_bytes()).hexdigest(),
                         "d40fa9d3a6e95635d4e0ece5eb9639ceb8198ec1137172fda497c78bca0953da")
        for key, module in (("adapter_sha256", nexus), ("oracle_sha256", original),
                            ("runner_sha256", trace_runner)):
            self.assertEqual(hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(), ref[key])
        self.assertEqual(hashlib.sha256(Path(economy_social_original.__file__).read_bytes()).hexdigest(),
                         "a6140e8221aadf9e5a1d9d1f48e25e20a88825c378e9d6e2174a6c61c5f53b91")
        self.assertEqual(ref["functions"], [
            {"name": name, "entry": f"0x{start:08X}", "end": f"0x{end:08X}"}
            for name, start, end in (nexus.TEMPLE, nexus.TERRITORY, nexus.CALCULATE)])

    def rows(self, case):
        return [(r["has_nexus"], r["planet"], r["research"]) for r in self.results[case]["factions"]]

    def test_owner_visibility_and_landmark_fields(self):
        baseline = self.rows("empty-map")
        for case in ("owner--1-visible-255", "owner-0-visible-255", "owner-7-visible-64",
                     "mark-fossil-6-0-0", "mark-unity-6-0-0", "mark-nexus-6-0-1",
                     "mark-nexus-6-1-0", "mark-nexus-6-127-0"):
            self.assertEqual(self.rows(case), baseline)
        self.assertEqual(self.rows("owner-7-visible-128"), baseline[:6] + [(True, 0, 1)])
        self.assertEqual(self.rows("mark-nexus_and_fossil-6-0-0"), self.rows("mark-nexus-6-0-0"))
        self.assertEqual(self.rows("mark-nexus-6-0-0")[5], (True, 2, 1))

    def test_two_centers_early_and_late(self):
        baseline = self.rows("empty-map")
        for mask, first, last in ((0, baseline[0], baseline[6]),
                                  (1, (True, 1, 2), baseline[6]),
                                  (2, baseline[0], (True, 0, 1)),
                                  (3, (True, 1, 2), (True, 0, 1))):
            self.assertEqual(self.rows(f"two-centers-1-7-visibility-{mask}"),
                             [first, *baseline[1:6], last])
        self.assertEqual(self.rows("two-centers-6-6-visibility-3"),
                         self.rows("two-centers-6-6-visibility-1"))

    def test_alien_and_human_rating_witnesses(self):
        self.assertEqual(self.rows("seven-centers-alien-mask-0"), [
            (True, 1, 2), (True, 1, 0), (True, 1, -2), (True, 1, 0),
            (True, 3, 0), (True, 2, 0), (True, 0, 0)])
        self.assertEqual(self.rows("seven-centers-alien-mask-254"), [
            (True, 1, 3), (True, 1, 1), (True, 1, -1), (True, 1, 1),
            (True, 3, 1), (True, 2, 1), (True, 0, 1)])
        for slot in range(1, 8):
            sample = self.rows(f"seven-centers-alien-mask-{1 << slot}")
            first = self.rows("seven-centers-alien-mask-0")
            last = self.rows("seven-centers-alien-mask-254")
            self.assertEqual(sample, first[:slot-1] + [last[slot-1]] + first[slot:])
        self.assertEqual(self.rows("innate--4-4-center-1"), [(False, -4, 4)] * 6 + [(True, -3, 5)])
        self.assertEqual(self.rows("innate--4-4-center-0"), [(False, -4, 4)] * 7)

    def test_staggered_tile_and_signed_field_packing(self):
        data = self.suite["cases"][0]["input"] | {
            "tiles": [tile(-1, 128, x=3, y=1, landmark="nexus_and_fossil", code=127, disabled=True),
                      tile(7, 2, x=4, y=2, landmark="unity")]}
        fields = dict(nexus.fixture(data))
        tiles = fields[nexus.TILES]
        self.assertEqual(len(tiles), 9 * 44)
        offset = 4 * 44
        self.assertEqual(tiles[offset+4], 128)
        self.assertEqual(struct.unpack_from("<b", tiles, offset+7), (-1,))
        self.assertEqual(struct.unpack_from("<I", tiles, offset+12), (0xFF00A000,))
        self.assertEqual(tiles[8*44+7], 7)
        self.assertEqual(tiles[:4*44], bytes(4*44))

    def test_rejects_malformed_fixtures(self):
        case = self.suite["cases"][0]
        data = case["input"]
        sample = tile(1, 2)
        edits = [dict(alien_mask=value) for value in (1, 255, -2, True)]
        edits += [{"innate_planet": [0]*8}, {"innate_research": [True]*7},
                  {"innate_research": [5]*7}, {"innate_planet": None},
                  {"extra": 0}, {"tiles": [sample, sample]}, {"tiles": [sample]*10}]
        for key, value in (("x", 1), ("x", 6), ("y", 3), ("owner", -2), ("owner", 8),
                           ("visibility", True), ("visibility", 256), ("code", 128),
                           ("disabled", 1), ("landmark", []), ("landmark", "temple")):
            edits.append({"tiles": [sample | {key: value}]})
        for change in edits:
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                nexus.validate_case(case | {"input": data | change})
        with self.assertRaises(ProtocolError):
            nexus.validate_case(case | {"algorithm": "wrong"})
        with self.assertRaises(ProtocolError):
            nexus.validate_case(case | {"input": {"tiles": []}})

    def test_executable_pin_precedes_optional_dependencies(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            executable = path / "terranx.exe"
            with executable.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            for mod in ("pefile", "unicorn"):
                (path / f"{mod}.py").write_text("raise AssertionError('optional import before pin')\n")
            result = subprocess.run(
                [sys.executable, "-S", "-m", "smax_expansion.nexus_original", "--exe", str(executable)],
                input=canonical(probe_request({"version": 1, "cases": self.suite["cases"][:1]})),
                env={**os.environ, "PYTHONPATH": os.pathsep.join((temp, str(ROOT)))},
                text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256", result.stderr)
        self.assertNotIn("AssertionError", result.stderr)
