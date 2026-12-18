"""Small synthetic-data tests for the stage4/prep reader and E1 checks.

No test reads the real exiD data.  Each test builds a tiny temporary dataset
with two E1 recording IDs (53 and 78) and two tiny Lanelet2 OSM files.
"""

from __future__ import annotations

from pathlib import Path
from contextlib import contextmanager
import shutil
import sys
import tempfile
import unittest
from unittest import mock
import uuid
import xml.etree.ElementTree as ET

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import exid_reader
import check_e1


def _make_temp_dir() -> Path:
    """Create a normal-permission temp dir.

    ``tempfile.TemporaryDirectory`` creates an owner-only directory on some
    Windows sandbox tokens, which blocks child directories.  A normal mkdir
    under the system temp base is sufficient here and is cleaned in teardown.
    """
    path = Path(tempfile.gettempdir()) / f"stage4_prep_test_{uuid.uuid4().hex}"
    path.mkdir()
    return path


@contextmanager
def _temp_dir():
    path = _make_temp_dir()
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


TRACK_COLUMNS = [
    "recordingId",
    "trackId",
    "frame",
    "trackLifetime",
    "xCenter",
    "yCenter",
    "heading",
    "width",
    "length",
    "xVelocity",
    "yVelocity",
    "xAcceleration",
    "yAcceleration",
    "laneletId",
    "latLaneCenterOffset",
    "laneWidth",
    "lonLaneletPos",
    "laneletLength",
    "leftAlongsideId",
    "rightAlongsideId",
    "leadDHW",
    "leadDV",
    "leadTHW",
    "leadTTC",
    "leadId",
    "rearId",
    "leftLeadId",
    "leftRearId",
    "rightLeadId",
    "rightRearId",
    "laneChange",
    "odrLaneId",
]


def _track(
    recording_id: int,
    track_id: int,
    frame: int,
    *,
    lanelet: str = "",
    lat: str = "",
    lane_width: str = "",
    lon_pos: str = "",
    lane_length: str = "",
    left_alongside: str = "",
    right_alongside: str = "",
    lead_id: int = -1,
    lead_ttc: float = -1.0,
    lead_dv: float = -1000.0,
) -> dict:
    return {
        "recordingId": recording_id,
        "trackId": track_id,
        "frame": frame,
        "trackLifetime": frame,
        "xCenter": 100.0 + frame,
        "yCenter": 200.0 + track_id,
        "heading": 90.0,
        "width": 2.0,
        "length": 4.5,
        "xVelocity": 10.0,
        "yVelocity": 0.0,
        "xAcceleration": 0.0,
        "yAcceleration": 0.0,
        "laneletId": lanelet,
        "latLaneCenterOffset": lat,
        "laneWidth": lane_width,
        "lonLaneletPos": lon_pos,
        "laneletLength": lane_length,
        "leftAlongsideId": left_alongside,
        "rightAlongsideId": right_alongside,
        "leadDHW": -1.0,
        "leadDV": lead_dv,
        "leadTHW": -1.0,
        "leadTTC": lead_ttc,
        "leadId": lead_id,
        "rearId": -1,
        "leftLeadId": -1,
        "leftRearId": -1,
        "rightLeadId": -1,
        "rightRearId": -1,
        "laneChange": 0,
        "odrLaneId": -1,
    }


def _write_osm(path: Path, lanelets: dict[int, tuple[int, int]]) -> None:
    root = ET.Element("osm", version="0.6")
    for lanelet_id, (left_way, right_way) in lanelets.items():
        relation = ET.SubElement(root, "relation", id=str(lanelet_id), version="1")
        ET.SubElement(relation, "member", type="way", ref=str(left_way), role="left")
        ET.SubElement(relation, "member", type="way", ref=str(right_way), role="right")
        ET.SubElement(relation, "tag", k="type", v="lanelet")
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


class PrepFixture(unittest.TestCase):
    """Tiny two-recording, two-map fixture shared by test methods."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = _make_temp_dir()
        cls.root = cls.tmp
        data = cls.root / "exid" / "extracted" / "data"
        maps = cls.root / "exid" / "extracted" / "maps" / "lanelet2"
        data.mkdir(parents=True)
        maps.mkdir(parents=True)

        # Location 3: lanelet 101 right boundary (way 11) is shared by 102
        # and 103 (one-to-many); 104 has no shared boundary.  999 is unknown.
        _write_osm(
            maps / "3_bergheim_roemer.osm",
            {101: (10, 11), 102: (11, 12), 103: (11, 13), 104: (20, 21)},
        )
        # Location 6: 201 right boundary (32) = 202 left boundary; 203 alone.
        _write_osm(
            maps / "6_merzenich_rather.osm",
            {201: (31, 32), 202: (32, 33), 203: (40, 41)},
        )

        cls.tracks_53 = [
            _track(53, 0, 0, lanelet="101;102", lat="-0.2;1.4",
                   lane_width="3.5;3.5", lon_pos="10.0;2.0", lane_length="50;20",
                   left_alongside="0", right_alongside="", lead_id=0),
            _track(53, 0, 1, lanelet="101", lat="-0.1", lane_width="3.5",
                   lon_pos="10.5", lane_length="50", left_alongside="0;7",
                   right_alongside=""),
            # Lat offset has one token while laneletId has two: must be flagged.
            _track(53, 0, 2, lanelet="101;102", lat="-0.3", lane_width="3.5;3.5",
                   lon_pos="11.0;1.5", lane_length="50;20", left_alongside="",
                   right_alongside="0"),
            _track(53, 0, 3),
            _track(53, 1, 0, lanelet="101", lat="0.2", lane_width="3.4",
                   lon_pos="5", lane_length="50"),
            _track(53, 1, 1, lanelet="101", lat="0.2", lane_width="3.4",
                   lon_pos="5", lane_length="50"),
            _track(53, 1, 2, lanelet="101", lat="0.2", lane_width="3.4",
                   lon_pos="5", lane_length="50"),
            _track(53, 2, 1, lanelet="999", lat="0", lane_width="3.6",
                   lon_pos="1", lane_length="30"),
            _track(53, 2, 2, lanelet="999", lat="0", lane_width="3.6",
                   lon_pos="1", lane_length="30"),
        ]
        cls.tracks_78 = [
            _track(78, 0, 0, lanelet="201", lat="0.1", lane_width="3.5",
                   lon_pos="1", lane_length="40", left_alongside="0"),
            _track(78, 0, 1, lanelet="201", lat="0.2", lane_width="3.5",
                   lon_pos="2", lane_length="40"),
            _track(78, 0, 2, lanelet="201", lat="0.3", lane_width="3.5",
                   lon_pos="3", lane_length="40"),
            _track(78, 1, 0, lanelet="201", lat="0.1", lane_width="3.5",
                   lon_pos="1", lane_length="40"),
            # Last row has a malformed laneletId to test the unparsed category.
            _track(78, 1, 1, lanelet="not-a-lanelet", lat="0.2", lane_width="3.5",
                   lon_pos="2", lane_length="40"),
        ]
        pd.DataFrame(cls.tracks_53, columns=TRACK_COLUMNS).to_csv(
            data / "53_tracks.csv", index=False
        )
        pd.DataFrame(cls.tracks_78, columns=TRACK_COLUMNS).to_csv(
            data / "78_tracks.csv", index=False
        )

        meta_53 = [
            (53, 0, 0, 4, 5, "car"),
            (53, 1, 0, 2, 3, "truck"),
            (53, 2, 1, 2, 2, "van"),
        ]
        meta_78 = [
            (78, 0, 0, 2, 3, "van"),
            (78, 1, 0, 1, 2, "car"),
        ]
        tm_cols = ["recordingId", "trackId", "initialFrame", "finalFrame",
                   "numFrames", "width", "length", "class"]
        pd.DataFrame(
            [dict(zip(tm_cols, [r, t, a, b, n, 2.0, 4.5, c]))
             for r, t, a, b, n, c in meta_53]
        ).to_csv(data / "53_tracksMeta.csv", index=False)
        pd.DataFrame(
            [dict(zip(tm_cols, [r, t, a, b, n, 2.0, 4.5, c]))
             for r, t, a, b, n, c in meta_78]
        ).to_csv(data / "78_tracksMeta.csv", index=False)

        for rid, lid, n in [(53, 3, 3), (78, 6, 2)]:
            pd.DataFrame([{
                "recordingId": rid, "locationId": lid, "frameRate": 25,
                "speedLimit": -0.2778, "weekday": "thursday", "startTime": 9,
                "duration": 4.0, "numTracks": n, "numVehicles": n, "numVRUs": 0,
            }]).to_csv(data / f"{rid}_recordingMeta.csv", index=False)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _copy_root(self, tmp: Path) -> Path:
        other = tmp / "copy"
        shutil.copytree(self.root, other)
        return other


class ReaderTests(PrepFixture):
    def test_fractional_keys_and_invalid_rate(self) -> None:
        for suffix, column, value in [
            ("tracks", "frame", "1.5"),
            ("tracksMeta", "trackId", ""),
            ("recordingMeta", "locationId", "3.5"),
            ("recordingMeta", "frameRate", "0"),
        ]:
            with self.subTest(column=column), _temp_dir() as td:
                root = self._copy_root(td)
                path = root / f"exid/extracted/data/53_{suffix}.csv"
                df = pd.read_csv(path, dtype=str, keep_default_na=False)
                df.loc[0, column] = value
                df.to_csv(path, index=False)
                with self.assertRaisesRegex(ValueError, column):
                    exid_reader.load_recording(root, 53)

    def test_empty_or_fractional_batch_refused_before_map_access(self) -> None:
        with mock.patch.object(check_e1, "_load_e1_maps", side_effect=AssertionError):
            with self.assertRaises(TypeError):
                check_e1.run_checks(self.root, [53.9], self.root)
            with self.assertRaises(ValueError):
                check_e1.run_checks(self.root, [], self.root)

    def test_vehicle_absent_while_frame_still_exists(self) -> None:
        rec = exid_reader.load_recording(self.root, 53)
        hit = exid_reader.get_frame(rec, 3)
        self.assertTrue(hit.frame_exists)
        self.assertEqual(hit.tracks["trackId"].tolist(), [0])

    def test_cross_recording_same_track_id_and_original_columns(self) -> None:
        r53 = exid_reader.load_recording(self.root, 53)
        r78 = exid_reader.load_recording(self.root, 78)
        # Same trackId exists in both recordings, with different classes.
        a = r53.tracks.loc[r53.tracks["trackId"].eq(0)]
        b = r78.tracks.loc[r78.tracks["trackId"].eq(0)]
        self.assertEqual(len(a), 4)
        self.assertEqual(len(b), 3)
        self.assertTrue(a["class"].eq("car").all())
        self.assertTrue(b["class"].eq("van").all())
        self.assertEqual(list(r53.tracks.columns[: len(TRACK_COLUMNS)]), TRACK_COLUMNS)
        self.assertEqual(list(r78.tracks.columns[: len(TRACK_COLUMNS)]), TRACK_COLUMNS)
        self.assertEqual(r53.tracks.columns[len(TRACK_COLUMNS)], "class")
        # Original sentinel values were not replaced or made absolute.
        row = r53.tracks.iloc[0]
        self.assertEqual(row["leadId"], 0)
        self.assertEqual(row["leadTTC"], -1.0)
        self.assertEqual(row["leadDV"], -1000.0)
        self.assertFalse(r53.speed_limit_valid)
        self.assertEqual(r53.recording_meta["speedLimit"], -0.2778)

    def test_parsed_lane_lists_and_zero_ids(self) -> None:
        rec = exid_reader.load_recording(self.root, 53)
        rows = rec.tracks.set_index(["trackId", "frame"])
        a = rows.loc[(0, 0)]
        self.assertEqual(a["laneletId"], "101;102")
        self.assertEqual(a["laneletId_parsed"], (101, 102))
        self.assertEqual(a["latLaneCenterOffset_parsed"], (-0.2, 1.4))
        self.assertEqual(a["laneWidth_parsed"], (3.5, 3.5))
        self.assertEqual(a["laneletLength_parsed"], (50.0, 20.0))
        self.assertEqual(a["leftAlongsideId"], "0")
        self.assertEqual(a["leftAlongsideId_parsed"], (0,))
        self.assertEqual(a["rightAlongsideId"], "")
        self.assertEqual(a["rightAlongsideId_parsed"], ())
        self.assertTrue(bool(a["laneFieldsAligned"]))
        b = rows.loc[(0, 1)]
        self.assertEqual(b["leftAlongsideId_parsed"], (0, 7))
        self.assertEqual(rows.loc[(0, 2), "rightAlongsideId_parsed"], (0,))
        self.assertEqual(rows.loc[(0, 3), "laneletId_parsed"], ())

    def test_misaligned_lane_values_are_flagged_not_taken_first(self) -> None:
        rec = exid_reader.load_recording(self.root, 53)
        row = rec.tracks.set_index(["trackId", "frame"]).loc[(0, 2)]
        self.assertEqual(row["laneletId_parsed"], (101, 102))
        self.assertEqual(row["latLaneCenterOffset_parsed"], (-0.3,))
        self.assertFalse(bool(row["laneFieldsAligned"]))
        self.assertIn("latLaneCenterOffset_length=1!=2", row["laneFieldsIssue"])
        self.assertIn("laneWidth_parsed", row)
        self.assertEqual(row["latLaneCenterOffset"], "-0.3")

    def test_tracks_meta_end_frame_short_not_padded(self) -> None:
        rec = exid_reader.load_recording(self.root, 53)
        meta = rec.tracks_meta.set_index("trackId").loc[0]
        actual = rec.tracks.loc[rec.tracks["trackId"].eq(0), "frame"]
        self.assertEqual(int(meta["finalFrame"]), 4)
        self.assertEqual(int(actual.max()), 3)
        self.assertEqual(len(actual), 4)
        with mock.patch.object(exid_reader.pd, "read_csv",
                               side_effect=AssertionError("CSV reread")):
            f4 = exid_reader.get_frame(rec, 4)
            f3 = exid_reader.get_frame(rec, 3)
        self.assertFalse(f4.frame_exists)
        self.assertTrue(f4.tracks.empty)
        self.assertTrue(f3.frame_exists)
        self.assertEqual(f3.tracks["trackId"].tolist(), [0])
        self.assertIn(0, rec.tracks["trackId"].tolist())
        # The declared final frame was not created by borrowing the last row.
        self.assertNotIn(4, rec.tracks["frame"].tolist())

    def test_get_frame_exact_and_reuses_loaded_recording(self) -> None:
        rec = exid_reader.load_recording(self.root, 53)
        with mock.patch.object(exid_reader.pd, "read_csv",
                               side_effect=AssertionError("CSV reread")):
            f0 = exid_reader.get_frame(rec, 0)
            f1 = exid_reader.get_frame(rec, 1)
            f2 = exid_reader.get_frame(rec, 2)
            f0_again = exid_reader.get_frame(rec, 0)
        self.assertTrue(f0.frame_exists)
        self.assertEqual(f0.tracks["trackId"].tolist(), [0, 1])
        self.assertEqual(sorted(f1.tracks["trackId"].tolist()), [0, 1, 2])
        self.assertEqual(sorted(f2.tracks["trackId"].tolist()), [0, 1, 2])
        self.assertEqual(len(f0_again.tracks), len(f0.tracks))
        # Returned copies do not mutate the loaded recording.
        f0.tracks.loc[f0.tracks.index[0], "trackId"] = 999
        self.assertEqual(rec.tracks.iloc[0]["trackId"], 0)

    def test_missing_frame_has_same_columns_and_flag(self) -> None:
        rec = exid_reader.load_recording(self.root, 53)
        missing = exid_reader.get_frame(rec, 9999)
        self.assertFalse(missing.frame_exists)
        self.assertTrue(missing.tracks.empty)
        pd.testing.assert_frame_equal(missing.tracks, rec.tracks.iloc[0:0])

    def test_non_e1_recording_refused_before_read(self) -> None:
        with mock.patch.object(exid_reader.pd, "read_csv",
                               side_effect=AssertionError("read should not occur")):
            with self.assertRaises(PermissionError):
                exid_reader.load_recording(self.root, 39)
            with self.assertRaises(PermissionError):
                exid_reader.load_recording(self.root, 9999)

    def test_duplicate_primary_key_raises(self) -> None:
        with _temp_dir() as td:
            other = self._copy_root(td)
            path = other / "exid/extracted/data/53_tracks.csv"
            df = pd.read_csv(path, dtype=str, keep_default_na=False)
            df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
            df.to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                exid_reader.load_recording(other, 53)

    def test_missing_class_raises(self) -> None:
        with _temp_dir() as td:
            other = self._copy_root(td)
            path = other / "exid/extracted/data/53_tracksMeta.csv"
            df = pd.read_csv(path, dtype=str, keep_default_na=False)
            df.loc[0, "class"] = ""
            df.to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "missing class"):
                exid_reader.load_recording(other, 53)


class CheckTests(PrepFixture):
    def test_run_checks_writes_two_tables_and_reports_anomalies(self) -> None:
        with _temp_dir() as td:
            out = td / "out"
            checks, lookup = check_e1.run_checks(self.root, [53, 78], out)
            self.assertEqual(sorted(p.name for p in out.iterdir()),
                             ["e1_checks.csv", "lanelet_lookup.csv"])
        self.assertEqual(len(checks), 2)
        a = checks.set_index("recordingId").loc[53]
        self.assertEqual(int(a["trackRows"]), 9)
        self.assertEqual(int(a["vehicles"]), 3)
        self.assertEqual(int(a["car"]), 1)
        self.assertEqual(int(a["truck"]), 1)
        self.assertEqual(int(a["van"]), 1)
        self.assertFalse(bool(a["speedLimitValid"]))
        self.assertEqual(int(a["duplicateKeys"]), 0)
        self.assertEqual(int(a["unmatchedClassRows"]), 0)
        self.assertEqual(int(a["finalFrameMismatchVehicles"]), 1)
        self.assertEqual(int(a["finalFrameEarlierVehicles"]), 1)
        self.assertEqual(int(a["numFramesMismatchVehicles"]), 1)
        self.assertEqual(int(a["finalFrameDeltaMin"]), 1)
        self.assertEqual(int(a["finalFrameDeltaMax"]), 1)
        self.assertEqual(a["finalFrameMismatchTrackIds"], "0")
        self.assertIn("trackId 0", a["tracksMetaMismatchDetails"])
        self.assertEqual(int(a["laneletSingleRows"]), 6)
        self.assertEqual(int(a["laneletMultiRows"]), 2)
        self.assertEqual(int(a["laneletEmptyRows"]), 1)
        self.assertEqual(int(a["laneletUnparsedRows"]), 0)
        self.assertEqual(int(a["laneletCategorySumRows"]), 9)
        self.assertTrue(bool(a["laneletCategoriesConsistent"]))
        self.assertEqual(int(a["laneletUnknownRows"]), 2)
        self.assertEqual(a["laneletUnknownIds"], "999")
        self.assertEqual(int(a["laneFieldIssueRows"]), 1)
        self.assertEqual(a["checkResult"], "PASS_WITH_WARNINGS")
        self.assertIn("finalFrame", a["reason"])
        self.assertEqual(len(lookup), 8)

        b = checks.set_index("recordingId").loc[78]
        self.assertEqual(int(b["trackRows"]), 5)
        self.assertEqual(int(b["vehicles"]), 2)
        self.assertEqual(int(b["car"]), 1)
        self.assertEqual(int(b["van"]), 1)
        self.assertEqual(int(b["laneletSingleRows"]), 4)
        self.assertEqual(int(b["laneletUnparsedRows"]), 1)
        self.assertEqual(int(b["laneletCategorySumRows"]), 5)
        self.assertTrue(bool(b["laneletCategoriesConsistent"]))
        self.assertEqual(b["checkResult"], "PASS_WITH_WARNINGS")

    def test_lanelet_lookup_shared_candidates_unknown_and_map_only(self) -> None:
        with _temp_dir() as td:
            _checks, lookup = check_e1.run_checks(self.root, [53], td / "out")
        by_key = lookup.set_index(["locationId", "laneletId"])
        l101 = by_key.loc[(3, 101)]
        self.assertEqual(l101["leftBoundaryWayIds"], "10")
        self.assertEqual(l101["rightBoundaryWayIds"], "11")
        self.assertEqual(l101["sharedBoundaryLinks"], "102:right:left;103:right:left")
        self.assertEqual(int(l101["sharedBoundaryLinkCount"]), 2)
        self.assertEqual(int(l101["observedRecordings"]), 1)
        self.assertEqual(int(l101["observedRows"]), 6)
        self.assertEqual(l101["matchStatus"], "map_observed")
        # Same-side sharing is retained too.
        self.assertEqual(
            by_key.loc[(3, 102), "sharedBoundaryLinks"],
            "101:left:right;103:left:left",
        )
        self.assertEqual(by_key.loc[(3, 104), "sharedBoundaryLinks"], "")
        self.assertEqual(by_key.loc[(3, 104), "matchStatus"], "map_only")
        unknown = by_key.loc[(3, 999)]
        self.assertEqual(unknown["matchStatus"], "observed_unknown")
        self.assertEqual(int(unknown["observedRecordings"]), 1)
        self.assertEqual(int(unknown["observedRows"]), 2)
        self.assertEqual(unknown["sharedBoundaryLinks"], "")
        # Map-only lanelets at a location with no selected recording are kept.
        self.assertEqual(by_key.loc[(6, 203), "matchStatus"], "map_only")
        self.assertEqual(
            by_key.loc[(6, 201), "sharedBoundaryLinks"], "202:right:left"
        )


if __name__ == "__main__":
    unittest.main()
