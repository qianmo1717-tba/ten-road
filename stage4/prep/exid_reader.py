"""E1-only, frame-exact reader for the exiD v2.0 trajectory files.

The module deliberately knows only the 23 E1 recording IDs.  It refuses other
recordings before constructing or opening any data path.

Public API
----------
load_recording(data_root, recording_id) -> RecordingData
get_frame(recording, frame) -> FrameResult

The original ``tracks.csv`` columns keep their original order and values.
A ``class`` column is appended from ``tracksMeta.csv``; parsed columns follow
it.  No adjacent-frame lookup, interpolation, or trajectory padding is done.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
import re
from typing import Any, Callable

import numpy as np
import pandas as pd


# E1 is defined by the recording metadata, not by filename prefixes.  These
# mappings were checked against recordingMeta.csv for the 23 E1 recordings.
E1_RECORDINGS: dict[int, int] = {
    **{rid: 3 for rid in range(53, 61)},   # location 3: 53--60
    **{rid: 6 for rid in range(78, 93)},   # location 6: 78--92
}
ALLOWED_LOCATION_IDS = frozenset({3, 6})
ALLOWED_CLASSES = ("car", "truck", "van")
KEY_COLUMNS = ("recordingId", "trackId", "frame")

# These seven fields are read as text first: they can contain semicolon lists
# or be empty.  Numeric columns are left for pandas' normal numeric parsing.
TEXT_COLUMNS = (
    "latLaneCenterOffset",
    "laneWidth",
    "laneletId",
    "lonLaneletPos",
    "laneletLength",
    "leftAlongsideId",
    "rightAlongsideId",
)
NUMERIC_LANE_COLUMNS = (
    "latLaneCenterOffset",
    "laneWidth",
    "lonLaneletPos",
    "laneletLength",
)
ALONGSIDE_COLUMNS = ("leftAlongsideId", "rightAlongsideId")
PARSED_COLUMNS = (
    "laneletId_parsed",
    "latLaneCenterOffset_parsed",
    "laneWidth_parsed",
    "lonLaneletPos_parsed",
    "laneletLength_parsed",
    "leftAlongsideId_parsed",
    "rightAlongsideId_parsed",
    "laneFieldsAligned",
    "laneFieldsIssue",
)

TRACK_REQUIRED = {
    "recordingId",
    "trackId",
    "frame",
    "laneletId",
    "latLaneCenterOffset",
    "laneWidth",
    "lonLaneletPos",
    "laneletLength",
    "leftAlongsideId",
    "rightAlongsideId",
}
META_REQUIRED = {
    "recordingId",
    "locationId",
    "frameRate",
}
TRACKMETA_REQUIRED = {
    "recordingId",
    "trackId",
    "initialFrame",
    "finalFrame",
    "numFrames",
    "class",
}


@dataclass
class RecordingData:
    """One validated exiD recording.

    recording_meta is the single recordingMeta row as a dict.
    tracks_meta is the original tracksMeta DataFrame.
    tracks is the original tracks DataFrame plus ``class`` and parsed columns.
    """

    recording_meta: dict[str, Any]
    tracks_meta: pd.DataFrame
    tracks: pd.DataFrame
    recording_id: int
    location_id: int
    frame_rate: float
    # exiD v2.0's E1 recordingMeta.speedLimit is -0.2778 m/s in every
    # segment.  The raw value stays in recording_meta; this flag is False for
    # non-positive (invalid) limits and must be checked before using it.
    speed_limit_valid: bool
    _frame_index: dict[int, np.ndarray] | None = field(
        default=None, init=False, repr=False
    )


@dataclass(frozen=True)
class FrameResult:
    """Result of an exact-frame lookup.

    ``frame_exists`` is False when the requested frame has no rows at all.
    In that case ``tracks`` is an empty DataFrame with exactly the same
    columns/dtypes as ``recording.tracks``. True requires an observed row.
    """

    frame: int
    frame_exists: bool
    tracks: pd.DataFrame

    @property
    def is_empty(self) -> bool:
        return len(self.tracks) == 0


_POSITIVE_ID = re.compile(r"^\d+$")
_SIGNED_ID = re.compile(r"^[+-]?\d+$")


def _text(value: Any) -> str:
    """Turn a raw field into text without changing meaningful tokens."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


def _parse_lanelet_ids(raw: Any) -> tuple[int, ...] | None:
    """Return ordered lanelet IDs; () for empty; None for malformed input."""
    text = _text(raw).strip()
    if text == "":
        return ()
    out: list[int] = []
    for part in text.split(";"):
        token = part.strip()
        if not _POSITIVE_ID.fullmatch(token):
            return None
        out.append(int(token))
    return tuple(out)


def _parse_numeric_list(raw: Any) -> tuple[float, ...] | None:
    """Parse a semicolon-separated numeric lane field; None if malformed."""
    text = _text(raw).strip()
    if text == "":
        return ()
    out: list[float] = []
    for part in text.split(";"):
        token = part.strip()
        if token == "":
            return None
        try:
            value = float(token)
        except ValueError:
            return None
        if not math.isfinite(value):
            return None
        out.append(value)
    return tuple(out)


def _parse_id_list(raw: Any) -> tuple[int, ...] | None:
    """Parse a semicolon-separated neighbor-ID list, preserving ID 0."""
    text = _text(raw).strip()
    if text == "":
        return ()
    out: list[int] = []
    for part in text.split(";"):
        token = part.strip()
        if not _SIGNED_ID.fullmatch(token):
            return None
        out.append(int(token))
    return tuple(out)


def _map_with_cache(series: pd.Series, parser: Callable[[Any], Any]) -> pd.Series:
    """Map a parser over strings, caching repeated raw tokens per field."""
    cache: dict[str, Any] = {}

    def one(value: Any) -> Any:
        key = _text(value)
        if key not in cache:
            cache[key] = parser(key)
        return cache[key]

    return series.map(one)


def _series_is_none(series: pd.Series) -> pd.Series:
    """Object Series of tuples/None -> boolean mask of None values."""
    return series.map(lambda value: value is None)


def _append_issue(issues: pd.Series, mask: pd.Series, text: str | pd.Series) -> None:
    """Append a semicolon-separated issue label to masked rows in place."""
    if not bool(mask.any()):
        return
    current = issues.loc[mask].astype(str)
    if isinstance(text, pd.Series):
        addition = text.loc[mask].astype(str)
    else:
        addition = pd.Series(text, index=current.index, dtype=str)
    replacement = np.where(current.eq(""), addition, current + ";" + addition)
    issues.loc[mask] = replacement


def _add_parsed_columns(tracks: pd.DataFrame) -> pd.DataFrame:
    """Add parsed list columns and an explicit lane-field alignment flag.

    The original text columns are not altered.  Lane-offset/width/position/
    length lists are aligned by position to the ordered laneletId list only
    when both lists have the same length and all tokens parse.  No first-item
    fallback is made for a misaligned row.
    """
    out = tracks
    parsed: dict[str, pd.Series] = {}

    parsed_lanelets = _map_with_cache(out["laneletId"], _parse_lanelet_ids)
    parsed["laneletId_parsed"] = parsed_lanelets

    for column in NUMERIC_LANE_COLUMNS:
        parsed[f"{column}_parsed"] = _map_with_cache(
            out[column], _parse_numeric_list
        )

    for column in ALONGSIDE_COLUMNS:
        parsed[f"{column}_parsed"] = _map_with_cache(out[column], _parse_id_list)

    lanelet_none = _series_is_none(parsed_lanelets)
    lanelet_count = parsed_lanelets.map(
        lambda value: -1 if value is None else len(value)
    )

    issues = pd.Series("", index=out.index, dtype=object)
    _append_issue(issues, lanelet_none, "laneletId_unparsed")

    for column in NUMERIC_LANE_COLUMNS:
        values = parsed[f"{column}_parsed"]
        none_mask = _series_is_none(values)
        _append_issue(issues, none_mask, f"{column}_unparsed")

        value_count = values.map(lambda x: -1 if x is None else len(x))
        mismatch = (~none_mask) & (~lanelet_none) & (value_count != lanelet_count)
        if bool(mismatch.any()):
            detail = (
                pd.Series(f"{column}_length=", index=out.index, dtype=object)
                + value_count.astype(str)
                + "!="
                + lanelet_count.astype(str)
            )
            _append_issue(issues, mismatch, detail)

    for column in (
        "laneletId_parsed",
        "latLaneCenterOffset_parsed",
        "laneWidth_parsed",
        "lonLaneletPos_parsed",
        "laneletLength_parsed",
        "leftAlongsideId_parsed",
        "rightAlongsideId_parsed",
    ):
        out[column] = parsed[column]
    out["laneFieldsAligned"] = issues.eq("")
    out["laneFieldsIssue"] = issues
    return out


def _validate_keys(table: pd.DataFrame, columns: tuple[str, ...]) -> None:
    """Reject ambiguous identifiers before joining or indexing by frame."""
    for column in columns:
        values = table[column]
        if not pd.api.types.is_integer_dtype(values) or (values < 0).any():
            raise ValueError(f"{column} must contain nonnegative integers")


def _read_recording_meta(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"recording metadata not found: {path}")
    frame = pd.read_csv(path)
    if len(frame) != 1:
        raise ValueError(f"expected exactly one recordingMeta row: {path}")
    missing = META_REQUIRED - set(frame.columns)
    if missing:
        raise ValueError(f"recordingMeta missing columns {sorted(missing)}")
    _validate_keys(frame, ("recordingId", "locationId"))
    if float(frame["frameRate"].iloc[0]) != 25.0:
        raise ValueError("expected frameRate 25 Hz for exiD v2.0 E1")
    return frame.to_dict(orient="records")[0]


def load_recording(data_root: str | Path, recording_id: int) -> RecordingData:
    """Load the validated E1 recording ``recording_id`` from ``data_root``.

    Steps: E1 range/location-id guard -> recordingMeta -> tracksMeta ->
    tracks -> many-to-one class join -> duplicate/key/class/row checks ->
    parsed lane columns.  The raw rows are never dropped, reordered, filled,
    or de-duplicated.

    Raises PermissionError for any recording outside E1 (before any read),
    ValueError for inconsistent metadata/keys/classes, and FileNotFoundError
    if the expected E1 recording file is absent.
    """
    if isinstance(recording_id, (bool, np.bool_)) or not isinstance(
        recording_id, (int, np.integer)
    ):
        raise TypeError("recording_id must be an integer")
    rid = int(recording_id)
    if rid not in E1_RECORDINGS:
        raise PermissionError(
            f"recording {rid} is outside the E1 development set; access refused"
        )

    root = Path(data_root)
    data_dir = root / "exid" / "extracted" / "data"
    meta = _read_recording_meta(data_dir / f"{rid:02d}_recordingMeta.csv")

    got_rid = meta.get("recordingId")
    try:
        got_rid_int = int(got_rid)
    except (TypeError, ValueError):
        raise ValueError(f"invalid recordingId in recordingMeta: {got_rid!r}")
    if got_rid_int != rid:
        raise ValueError(
            f"requested recording {rid} but recordingMeta reports {got_rid_int}"
        )

    location_id = int(meta["locationId"])
    if location_id not in ALLOWED_LOCATION_IDS or location_id != E1_RECORDINGS[rid]:
        raise PermissionError(
            f"locationId {location_id} for recording {rid} is not the expected E1 location"
        )

    tm_path = data_dir / f"{rid:02d}_tracksMeta.csv"
    tr_path = data_dir / f"{rid:02d}_tracks.csv"
    if not tm_path.is_file():
        raise FileNotFoundError(f"tracksMeta not found: {tm_path}")
    if not tr_path.is_file():
        raise FileNotFoundError(f"tracks not found: {tr_path}")

    tracks_meta = pd.read_csv(tm_path)
    missing_tm = TRACKMETA_REQUIRED - set(tracks_meta.columns)
    if missing_tm:
        raise ValueError(f"tracksMeta missing columns {sorted(missing_tm)}")
    _validate_keys(tracks_meta, ("recordingId", "trackId"))
    if tracks_meta["recordingId"].nunique(dropna=False) != 1 or int(
        tracks_meta["recordingId"].iloc[0]
    ) != rid:
        raise ValueError(f"tracksMeta recordingId does not match {rid}")
    if tracks_meta.duplicated(["recordingId", "trackId"]).any():
        raise ValueError(f"duplicate (recordingId, trackId) in tracksMeta for {rid}")
    if tracks_meta["class"].isna().any():
        raise ValueError(f"tracksMeta has missing class for {rid}")
    bad_classes = sorted(set(tracks_meta["class"].astype(str)) - set(ALLOWED_CLASSES))
    if bad_classes:
        raise ValueError(f"unexpected vehicle classes for {rid}: {bad_classes}")

    tracks = pd.read_csv(
        tr_path,
        dtype={column: "string" for column in TEXT_COLUMNS},
        keep_default_na=False,
        low_memory=False,
    )
    missing_tr = TRACK_REQUIRED - set(tracks.columns)
    if missing_tr:
        raise ValueError(f"tracks missing columns {sorted(missing_tr)}")
    _validate_keys(tracks, KEY_COLUMNS)
    if tracks["recordingId"].nunique(dropna=False) != 1 or int(
        tracks["recordingId"].iloc[0]
    ) != rid:
        raise ValueError(f"tracks recordingId does not match {rid}")

    duplicates_before = tracks.duplicated(list(KEY_COLUMNS), keep="first")
    if bool(duplicates_before.any()):
        raise ValueError(
            f"duplicate (recordingId, trackId, frame) in {rid}: "
            f"{int(duplicates_before.sum())} extra rows"
        )

    row_count_before = len(tracks)
    class_lookup = tracks_meta[["recordingId", "trackId", "class"]].copy()
    # A left merge preserves each track row and its original order.  validate
    # also makes an accidental duplicate right-side key an explicit error.
    joined = tracks.merge(
        class_lookup,
        on=["recordingId", "trackId"],
        how="left",
        sort=False,
        validate="many_to_one",
        indicator=True,
    )
    if len(joined) != row_count_before:
        raise ValueError(
            f"row count changed after class join for {rid}: "
            f"{row_count_before} -> {len(joined)}"
        )
    unmatched = joined["_merge"].eq("left_only")
    if bool(unmatched.any()):
        raise ValueError(
            f"tracks rows without a tracksMeta class for {rid}: {int(unmatched.sum())}"
        )
    if joined["class"].isna().any():
        raise ValueError(f"missing class after join for {rid}")
    if joined.duplicated(list(KEY_COLUMNS), keep="first").any():
        raise ValueError(f"class join introduced duplicate keys for {rid}")

    # Tracks present in tracksMeta but with no track rows are also a conflict;
    # never hide a zero-row/unknown vehicle silently.
    track_ids = set(joined["trackId"].tolist())
    meta_ids = set(tracks_meta["trackId"].tolist())
    if track_ids != meta_ids:
        only_tracks = sorted(track_ids - meta_ids)
        only_meta = sorted(meta_ids - track_ids)
        raise ValueError(
            f"tracks/tracksMeta trackId mismatch for {rid}: "
            f"only_tracks={only_tracks[:10]}, only_meta={only_meta[:10]}"
        )

    joined = joined.drop(columns=["_merge"])
    joined = joined.reset_index(drop=True)
    joined = _add_parsed_columns(joined)

    # Keep the original numeric types and values; only the inserted class and
    # parsed helper columns change the schema.
    joined.attrs.update(
        recording_id=rid,
        location_id=location_id,
        frame_rate=float(meta["frameRate"]),
    )

    try:
        speed_limit_valid = float(meta.get("speedLimit")) > 0
    except (TypeError, ValueError):
        speed_limit_valid = False

    return RecordingData(
        recording_meta=meta,
        tracks_meta=tracks_meta,
        tracks=joined,
        recording_id=rid,
        location_id=location_id,
        frame_rate=float(meta["frameRate"]),
        speed_limit_valid=speed_limit_valid,
    )


def _build_frame_index(recording: RecordingData) -> dict[int, np.ndarray]:
    """Build and cache a position index once per loaded RecordingData."""
    if recording._frame_index is None:
        grouped = recording.tracks.groupby("frame", sort=False).indices
        recording._frame_index = {int(frame): positions for frame, positions in grouped.items()}
    return recording._frame_index


def get_frame(recording: RecordingData, frame: int) -> FrameResult:
    """Return only the rows whose original ``frame`` equals ``frame``.

    The lookup uses the already-loaded RecordingData.  On the first call a
    position index is built and stored on the recording; later calls reuse it
    and never read a CSV again.  A missing frame returns FrameResult with
    frame_exists=False and an empty DataFrame with the identical columns and
    dtypes.  There is no nearest-frame fallback and no padding.
    """
    if isinstance(frame, (bool, np.bool_)) or not isinstance(frame, (int, np.integer)):
        raise TypeError("frame must be an integer")
    wanted = int(frame)
    index = _build_frame_index(recording)
    positions = index.get(wanted)
    if positions is None:
        empty = recording.tracks.iloc[0:0].copy()
        return FrameResult(frame=wanted, frame_exists=False, tracks=empty)
    rows = recording.tracks.iloc[positions].copy()
    return FrameResult(frame=wanted, frame_exists=True, tracks=rows)
