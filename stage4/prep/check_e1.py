"""Map/original-ID checks for the E1 exiD development recordings.

Run from the repository root, for example::

    python stage4/prep/check_e1.py --data-root dataset --recordings 53 78 \
        --out "<private>/pilot"
    python stage4/prep/check_e1.py --data-root dataset --all-e1 \
        --out "<private>/full"

Only E1 recording IDs (53--60, 78--92) can be requested.  The only written
files are two UTF-8 CSVs: e1_checks.csv and lanelet_lookup.csv.  No copies of
trajectories or maps are written.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gc
from pathlib import Path
import sys
from typing import Any, Iterable, Sequence
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

try:  # running as a script: python stage4/prep/check_e1.py
    from exid_reader import E1_RECORDINGS, RecordingData, load_recording
except ImportError:  # package-style import for a test runner
    from .exid_reader import E1_RECORDINGS, RecordingData, load_recording


LOCATION_NAMES = {3: "Bergheim Römer", 6: "Merzenich Rather"}
MAP_FILES = {3: "3_bergheim_roemer.osm", 6: "6_merzenich_rather.osm"}
LOCATION_ORDER = (3, 6)

E1_CHECK_COLUMNS = [
    "locationId",
    "locationName",
    "recordingId",
    "frameRate",
    "speedLimitValid",
    "trackRows",
    "vehicles",
    "car",
    "truck",
    "van",
    "duplicateKeys",
    "unmatchedClassRows",
    "metaNumTracks",
    "tracksMetaRows",
    "metaNumVehicles",
    "firstFrameMismatchVehicles",
    "finalFrameMismatchVehicles",
    "finalFrameEarlierVehicles",
    "finalFrameLaterVehicles",
    "numFramesMismatchVehicles",
    "finalFrameDeltaMin",
    "finalFrameDeltaMax",
    "finalFrameMismatchTrackIds",
    "tracksMetaMismatchDetails",
    "laneletSingleRows",
    "laneletMultiRows",
    "laneletEmptyRows",
    "laneletUnparsedRows",
    "laneletCategorySumRows",
    "laneletCategoriesConsistent",
    "laneletUnknownRows",
    "laneletUnknownIds",
    "laneFieldIssueRows",
    "checkResult",
    "reason",
]

LOOKUP_COLUMNS = [
    "locationId",
    "locationName",
    "laneletId",
    "leftBoundaryWayIds",
    "rightBoundaryWayIds",
    "sharedBoundaryLinks",
    "sharedBoundaryLinkCount",
    "observedRecordings",
    "observedRows",
    "matchStatus",
]


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _join_ints(values: Iterable[int]) -> str:
    return ";".join(str(int(value)) for value in values)


def read_lanelet_map(path: str | Path) -> dict[int, dict[str, tuple[int, ...]]]:
    """Read lanelet relations from an OSM XML file.

    Returns ``{lanelet_id: {"left": (...way IDs...), "right": (...)}}`` for
    relations whose tag type=lanelet.  Only member type=way with role left or
    right is recorded.  Boundary IDs preserve the XML member order.
    """
    tree = ET.parse(path)
    lanes: dict[int, dict[str, tuple[int, ...]]] = {}
    for element in tree.getroot().iter():
        if _local_name(element.tag) != "relation":
            continue
        tags = {
            tag.attrib.get("k"): tag.attrib.get("v")
            for tag in element
            if _local_name(tag.tag) == "tag"
        }
        if tags.get("type") != "lanelet":
            continue
        lanelet_id = int(element.attrib["id"])
        boundaries: dict[str, list[int]] = {"left": [], "right": []}
        for member in element:
            if _local_name(member.tag) != "member":
                continue
            role = member.attrib.get("role")
            if member.attrib.get("type") != "way" or role not in boundaries:
                continue
            ref = int(member.attrib["ref"])
            # A well-formed lanelet normally has one way per side.  Preserve
            # order and retain more than one if the source gives several.
            if ref not in boundaries[role]:
                boundaries[role].append(ref)
        if lanelet_id in lanes:
            raise ValueError(f"duplicate lanelet relation id {lanelet_id} in {path}")
        lanes[lanelet_id] = {
            "left": tuple(boundaries["left"]),
            "right": tuple(boundaries["right"]),
        }
    return lanes


def _shared_boundary_links(
    lanes: dict[int, dict[str, tuple[int, ...]]]
) -> dict[int, tuple[tuple[int, str, str], ...]]:
    """Return per-lanelet triples (other_lanelet, own_side, other_side).

    A way used by more than one other lanelet keeps all matches.  The result
    is only a geometric boundary-sharing candidate list; it does not assert
    same direction, legal lane change, or an available gap.
    """
    by_way: dict[int, list[tuple[int, str]]] = defaultdict(list)
    for lanelet_id, boundaries in lanes.items():
        for side in ("left", "right"):
            for way_id in boundaries[side]:
                by_way[way_id].append((lanelet_id, side))

    links: dict[int, tuple[tuple[int, str, str], ...]] = {}
    for lanelet_id, boundaries in lanes.items():
        found: set[tuple[int, str, str]] = set()
        for own_side in ("left", "right"):
            for way_id in boundaries[own_side]:
                for other_id, other_side in by_way[way_id]:
                    if other_id != lanelet_id:
                        found.add((other_id, own_side, other_side))
        links[lanelet_id] = tuple(
            sorted(found, key=lambda item: (item[0], item[1], item[2]))
        )
    return links


def _load_e1_maps(data_root: Path) -> dict[int, dict[str, Any]]:
    maps: dict[int, dict[str, Any]] = {}
    for location_id in LOCATION_ORDER:
        path = (
            data_root
            / "exid"
            / "extracted"
            / "maps"
            / "lanelet2"
            / MAP_FILES[location_id]
        )
        if not path.is_file():
            raise FileNotFoundError(f"E1 map not found: {path}")
        lanes = read_lanelet_map(path)
        maps[location_id] = {
            "lanes": lanes,
            "links": _shared_boundary_links(lanes),
            "ids": set(lanes),
        }
    return maps


def _lanelet_statistics(
    tracks: pd.DataFrame, map_ids: set[int]
) -> dict[str, Any]:
    parsed = tracks["laneletId_parsed"]
    empty = parsed.map(lambda values: values is not None and len(values) == 0)
    valid = parsed.map(lambda values: values is not None)
    lengths = parsed.map(lambda values: -1 if values is None else len(values))
    single = valid & lengths.eq(1)
    multi = valid & lengths.gt(1)
    unparsed = ~valid

    counts: Counter[int] = Counter()
    for values in parsed:
        if values:
            counts.update(values)
    observed_ids = set(counts)
    unknown_ids = sorted(observed_ids - map_ids)
    if unknown_ids:
        unknown_set = set(unknown_ids)
        unknown_rows = int(
            parsed.map(
                lambda values: values is not None
                and not set(values).isdisjoint(unknown_set)
            ).sum()
        )
    else:
        unknown_rows = 0

    category_sum = int(empty.sum() + single.sum() + multi.sum() + unparsed.sum())
    return {
        "laneletSingleRows": int(single.sum()),
        "laneletMultiRows": int(multi.sum()),
        "laneletEmptyRows": int(empty.sum()),
        "laneletUnparsedRows": int(unparsed.sum()),
        "laneletCategorySumRows": category_sum,
        "laneletCategoriesConsistent": bool(category_sum == len(tracks)),
        "laneletUnknownRows": unknown_rows,
        "laneletUnknownIds": _join_ints(unknown_ids),
        "laneFieldIssueRows": int((~tracks["laneFieldsAligned"]).sum()),
        # Private side products used to build lanelet_lookup.csv; not written
        # into a full copy of the trajectories.
        "_observed_counts": counts,
        "_observed_ids": observed_ids,
    }


def _tracks_meta_check(
    recording: RecordingData,
) -> dict[str, Any]:
    tracks = recording.tracks
    meta = recording.tracks_meta
    actual = (
        tracks.groupby("trackId", sort=False)
        .agg(
            actualInitialFrame=("frame", "min"),
            actualFinalFrame=("frame", "max"),
            actualRows=("frame", "size"),
        )
        .reset_index()
    )
    compare = meta[
        ["trackId", "initialFrame", "finalFrame", "numFrames"]
    ].merge(actual, on="trackId", how="left", validate="one_to_one", sort=False)
    if compare["actualFinalFrame"].isna().any():
        raise ValueError("a tracksMeta vehicle has no rows in tracks")

    initial_mismatch = compare["initialFrame"].ne(compare["actualInitialFrame"])
    final_mismatch = compare["finalFrame"].ne(compare["actualFinalFrame"])
    num_mismatch = compare["numFrames"].ne(compare["actualRows"])
    final_delta = compare["finalFrame"] - compare["actualFinalFrame"]

    mismatched = compare[initial_mismatch | final_mismatch | num_mismatch].sort_values("trackId")
    detail_parts: list[str] = []
    for row in mismatched.itertuples(index=False):
        fields: list[str] = []
        if int(row.initialFrame) != int(row.actualInitialFrame):
            fields.append(f"initialFrame={row.initialFrame}/{row.actualInitialFrame}")
        if int(row.finalFrame) != int(row.actualFinalFrame):
            fields.append(f"finalFrame={row.finalFrame}/{row.actualFinalFrame}")
        if int(row.numFrames) != int(row.actualRows):
            fields.append(f"numFrames={row.numFrames}/{row.actualRows}")
        detail_parts.append(f"trackId {row.trackId}: " + ", ".join(fields))

    final_ids = compare.loc[final_mismatch, "trackId"].astype(str).tolist()
    return {
        "firstFrameMismatchVehicles": int(initial_mismatch.sum()),
        "finalFrameMismatchVehicles": int(final_mismatch.sum()),
        "finalFrameEarlierVehicles": int((final_delta > 0).sum()),
        "finalFrameLaterVehicles": int((final_delta < 0).sum()),
        "numFramesMismatchVehicles": int(num_mismatch.sum()),
        "finalFrameDeltaMin": int(final_delta[final_mismatch].min())
        if bool(final_mismatch.any())
        else "",
        "finalFrameDeltaMax": int(final_delta[final_mismatch].max())
        if bool(final_mismatch.any())
        else "",
        "finalFrameMismatchTrackIds": ";".join(final_ids),
        "tracksMetaMismatchDetails": "; ".join(detail_parts),
    }


def _profile_recording(
    recording: RecordingData, map_ids: set[int]
) -> tuple[dict[str, Any], Counter[int], set[int], list[int]]:
    tracks = recording.tracks
    meta = recording.recording_meta
    # Report vehicle counts per class (one per recordingId+trackId), not
    # frame-row counts.  tracksMeta is validated one-to-one with tracks.
    classes = recording.tracks_meta["class"].value_counts().to_dict()
    lanelet_stats = _lanelet_statistics(tracks, map_ids)
    observed_counts = lanelet_stats.pop("_observed_counts")
    observed_ids = lanelet_stats.pop("_observed_ids")
    meta_check = _tracks_meta_check(recording)

    vehicle_count = int(
        tracks[["recordingId", "trackId"]].drop_duplicates().shape[0]
    )
    track_rows = int(len(tracks))
    tracks_meta_rows = int(len(recording.tracks_meta))
    duplicate_keys = int(
        tracks.duplicated(["recordingId", "trackId", "frame"], keep="first").sum()
    )
    unmatched_class = int(tracks["class"].isna().sum())
    try:
        meta_num_tracks = int(meta.get("numTracks", ""))
    except (TypeError, ValueError):
        meta_num_tracks = ""
    try:
        meta_num_vehicles = int(meta.get("numVehicles", ""))
    except (TypeError, ValueError):
        meta_num_vehicles = ""
    try:
        num_vrus = int(meta.get("numVRUs", 0))
    except (TypeError, ValueError):
        num_vrus = -1

    failures: list[str] = []
    warnings: list[str] = []
    if duplicate_keys:
        failures.append(f"duplicate (recordingId,trackId,frame) extra rows={duplicate_keys}")
    if unmatched_class:
        failures.append(f"rows without class={unmatched_class}")
    if vehicle_count != tracks_meta_rows:
        failures.append(
            f"vehicles={vehicle_count} differs from tracksMetaRows={tracks_meta_rows}"
        )
    if tracks_meta_rows != meta_num_tracks:
        failures.append(
            f"tracksMetaRows={tracks_meta_rows} differs from recordingMeta.numTracks={meta_num_tracks}"
        )
    if meta_num_vehicles != vehicle_count:
        warnings.append(
            f"recordingMeta.numVehicles={meta_num_vehicles} differs from vehicles={vehicle_count}"
        )
    if num_vrus != 0:
        warnings.append(f"recordingMeta.numVRUs={num_vrus} (expected no VRUs in E1)")
    if sum(int(classes.get(c, 0)) for c in ("car", "truck", "van")) != vehicle_count:
        failures.append("vehicle class counts do not sum to vehicles")
    if not lanelet_stats["laneletCategoriesConsistent"]:
        failures.append("lanelet single/multi/empty/unparsed rows do not sum to trackRows")

    if meta_check["firstFrameMismatchVehicles"]:
        warnings.append(
            f"tracksMeta initialFrame mismatch vehicles={meta_check['firstFrameMismatchVehicles']}"
        )
    if meta_check["finalFrameMismatchVehicles"]:
        warnings.append(
            f"tracksMeta finalFrame mismatch vehicles={meta_check['finalFrameMismatchVehicles']} "
            f"(delta min/max={meta_check['finalFrameDeltaMin']}/{meta_check['finalFrameDeltaMax']})"
        )
    if meta_check["numFramesMismatchVehicles"]:
        warnings.append(
            f"tracksMeta numFrames mismatch vehicles={meta_check['numFramesMismatchVehicles']}"
        )
    if lanelet_stats["laneFieldIssueRows"]:
        warnings.append(
            f"laneFieldsAligned=False rows={lanelet_stats['laneFieldIssueRows']}"
        )
    if lanelet_stats["laneletUnknownRows"]:
        warnings.append(
            f"unknown lanelet rows={lanelet_stats['laneletUnknownRows']} "
            f"ids={lanelet_stats['laneletUnknownIds']}"
        )
    if lanelet_stats["laneletUnparsedRows"]:
        warnings.append(
            f"unparsed laneletId rows={lanelet_stats['laneletUnparsedRows']}"
        )

    if failures:
        result = "FAIL"
    elif warnings:
        result = "PASS_WITH_WARNINGS"
    else:
        result = "PASS"
    reason = "; ".join(failures + warnings)

    row: dict[str, Any] = {
        "locationId": recording.location_id,
        "locationName": LOCATION_NAMES[recording.location_id],
        "recordingId": recording.recording_id,
        "frameRate": recording.frame_rate,
        "speedLimitValid": recording.speed_limit_valid,
        "trackRows": track_rows,
        "vehicles": vehicle_count,
        "car": int(classes.get("car", 0)),
        "truck": int(classes.get("truck", 0)),
        "van": int(classes.get("van", 0)),
        "duplicateKeys": duplicate_keys,
        "unmatchedClassRows": unmatched_class,
        "metaNumTracks": meta_num_tracks,
        "tracksMetaRows": tracks_meta_rows,
        "metaNumVehicles": meta_num_vehicles,
        **meta_check,
        **lanelet_stats,
        "checkResult": result,
        "reason": reason,
    }
    return row, observed_counts, observed_ids, [int(x) for x in lanelet_stats["laneletUnknownIds"].split(";") if x]


def _failure_row(recording_id: int, message: str) -> dict[str, Any]:
    row: dict[str, Any] = {column: "" for column in E1_CHECK_COLUMNS}
    row.update(
        {
            "locationId": E1_RECORDINGS.get(recording_id, ""),
            "locationName": LOCATION_NAMES.get(E1_RECORDINGS.get(recording_id, -1), ""),
            "recordingId": recording_id,
            "checkResult": "FAIL",
            "reason": message,
        }
    )
    return row


def _build_lookup(
    maps: dict[int, dict[str, Any]],
    observed_recordings: dict[int, dict[int, set[int]]],
    observed_rows: dict[int, Counter[int]],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for location_id in LOCATION_ORDER:
        lanes = maps[location_id]["lanes"]
        links = maps[location_id]["links"]
        all_ids = sorted(set(lanes) | set(observed_rows[location_id]))
        for lanelet_id in all_ids:
            in_map = lanelet_id in lanes
            boundaries = lanes.get(lanelet_id)
            link_values = links.get(lanelet_id, ())
            link_text = ";".join(
                f"{other}:{own_side}:{other_side}"
                for other, own_side, other_side in link_values
            )
            obs_recordings = len(observed_recordings[location_id].get(lanelet_id, set()))
            obs_rows = int(observed_rows[location_id].get(lanelet_id, 0))
            if not in_map:
                match_status = "observed_unknown"
            elif boundaries is None or not boundaries["left"] or not boundaries["right"]:
                match_status = "map_incomplete"
            elif obs_recordings:
                match_status = "map_observed"
            else:
                match_status = "map_only"

            rows.append(
                {
                    "locationId": location_id,
                    "locationName": LOCATION_NAMES[location_id],
                    "laneletId": lanelet_id,
                    "leftBoundaryWayIds": _join_ints(boundaries["left"])
                    if boundaries is not None
                    else "",
                    "rightBoundaryWayIds": _join_ints(boundaries["right"])
                    if boundaries is not None
                    else "",
                    "sharedBoundaryLinks": link_text,
                    "sharedBoundaryLinkCount": len(link_values),
                    "observedRecordings": obs_recordings,
                    "observedRows": obs_rows,
                    "matchStatus": match_status,
                }
            )
    return pd.DataFrame(rows, columns=LOOKUP_COLUMNS)


def run_checks(
    data_root: str | Path,
    recording_ids: Sequence[int],
    out_dir: str | Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run the E1 map/ID checks and write exactly the two private CSVs.

    Returns ``(e1_checks, lanelet_lookup)``.  E1-invalid recording IDs raise
    PermissionError before any trajectory/map processing.  Per-recording load
    failures are recorded as FAIL rows rather than silently omitted.
    """
    ids = list(recording_ids)
    if not ids:
        raise ValueError("at least one E1 recording is required")
    if any(isinstance(i, (bool, np.bool_)) or not isinstance(i, (int, np.integer)) for i in ids):
        raise TypeError("recording IDs must be integers")
    if len(set(ids)) != len(ids):
        raise ValueError("recording_ids contains duplicates; use each once")
    for recording_id in ids:
        if recording_id not in E1_RECORDINGS:
            raise PermissionError(
                f"recording {recording_id} is outside the E1 development set; access refused"
            )

    root = Path(data_root)
    maps = _load_e1_maps(root)
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # Writable private aggregation only: per-ID counts and sets, never tracks.
    observed_recordings: dict[int, dict[int, set[int]]] = {
        location_id: defaultdict(set) for location_id in LOCATION_ORDER
    }
    observed_rows: dict[int, Counter[int]] = {
        location_id: Counter() for location_id in LOCATION_ORDER
    }
    check_rows: list[dict[str, Any]] = []

    for recording_id in ids:
        recording: RecordingData | None = None
        try:
            recording = load_recording(root, recording_id)
            location_id = recording.location_id
            row, counts, observed_ids, unknown_ids = _profile_recording(
                recording, maps[location_id]["ids"]
            )
            check_rows.append(row)
            observed_rows[location_id].update(counts)
            for lanelet_id in observed_ids:
                observed_recordings[location_id][int(lanelet_id)].add(recording_id)
        except Exception as exc:  # record the segment and keep going
            check_rows.append(_failure_row(recording_id, str(exc)))
        finally:
            # Explicitly drop the only reference to this segment's trajectory
            # table before moving to the next recording.
            del recording
            gc.collect()

    checks = pd.DataFrame(check_rows, columns=E1_CHECK_COLUMNS)
    lookup = _build_lookup(maps, observed_recordings, observed_rows)
    checks.to_csv(out_path / "e1_checks.csv", index=False, encoding="utf-8")
    lookup.to_csv(out_path / "lanelet_lookup.csv", index=False, encoding="utf-8")
    return checks, lookup


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="E1-only exiD lanelet/map and tracksMeta checks"
    )
    parser.add_argument(
        "--data-root",
        default="dataset",
        help="Data root containing exid/extracted/... (default: dataset)",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--recordings",
        nargs="+",
        type=int,
        help="E1 recording IDs; e.g. --recordings 53 78 (pilot) then --all-e1",
    )
    group.add_argument(
        "--all-e1",
        action="store_true",
        help="Run the 23 E1 recordings (53--60 and 78--92)",
    )
    parser.add_argument("--out", required=True, help="Private output directory (outside repository)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    recording_ids = sorted(E1_RECORDINGS) if args.all_e1 else args.recordings
    try:
        checks, _lookup = run_checks(args.data_root, recording_ids, args.out)
    except PermissionError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"recordings processed: {len(checks)}")
    print("checkResult counts: " + str(checks["checkResult"].value_counts().to_dict()))
    for location_id in LOCATION_ORDER:
        part = checks[checks["locationId"].astype(str) == str(location_id)]
        if len(part):
            print(
                f"location {location_id}: recordings={len(part)}, "
                f"trackRows={int(pd.to_numeric(part['trackRows'], errors='coerce').sum())}, "
                f"vehicles={int(pd.to_numeric(part['vehicles'], errors='coerce').sum())}, "
                f"car={int(pd.to_numeric(part['car'], errors='coerce').sum())}, "
                f"truck={int(pd.to_numeric(part['truck'], errors='coerce').sum())}, "
                f"van={int(pd.to_numeric(part['van'], errors='coerce').sum())}"
            )
    print(f"wrote: {Path(args.out) / 'e1_checks.csv'}")
    print(f"wrote: {Path(args.out) / 'lanelet_lookup.csv'}")
    return 0 if not (checks["checkResult"] == "FAIL").any() else 1


if __name__ == "__main__":
    raise SystemExit(main())
