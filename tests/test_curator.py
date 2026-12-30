"""Unit tests for Ode's pure Spotify curation and deduplication engine."""

from __future__ import annotations

import unittest

from lilt.spotify.curator import (
    ExplicitMode,
    FilterConfig,
    apply_filters,
    curate_tracks,
    deduplicate_tracks,
    normalize_track_id,
    normalize_track_uri,
    subtract_tracks,
)
from lilt.spotify.models import SpotifyTrack


def _track(
    tid: str,
    *,
    name: str = "Song",
    explicit: bool = False,
    popularity: int = 50,
    duration_ms: int = 180_000,
    isrc: str = "",
) -> SpotifyTrack:
    return SpotifyTrack(
        id=tid,
        uri=f"spotify:track:{tid}",
        name=name,
        artists=("Artist",),
        album="Album",
        duration_ms=duration_ms,
        explicit=explicit,
        popularity=popularity,
        isrc=isrc,
    )


class TestNormalization(unittest.TestCase):
    def test_normalize_track_id_variants(self) -> None:
        self.assertEqual(normalize_track_id("4cOdK2wGLETKBW3PvgPWqT"), "4cOdK2wGLETKBW3PvgPWqT")
        self.assertEqual(
            normalize_track_id("spotify:track:4cOdK2wGLETKBW3PvgPWqT"),
            "4cOdK2wGLETKBW3PvgPWqT",
        )
        self.assertEqual(
            normalize_track_id("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT?si=abc"),
            "4cOdK2wGLETKBW3PvgPWqT",
        )
        self.assertEqual(
            normalize_track_id("https://open.spotify.com/intl-es/track/4cOdK2wGLETKBW3PvgPWqT"),
            "4cOdK2wGLETKBW3PvgPWqT",
        )
        self.assertEqual(normalize_track_uri("4cOdK2wGLETKBW3PvgPWqT"), "spotify:track:4cOdK2wGLETKBW3PvgPWqT")
        self.assertEqual(normalize_track_id("   "), "")


class TestCurator(unittest.TestCase):
    def test_deduplicate_by_id_and_isrc_preserves_order(self) -> None:
        tracks = [
            _track("t1", name="First", isrc="USRC17607839"),
            _track("t2", name="Second"),
            _track("t1", name="Duplicate ID"),
            _track("t3", name="Remaster Same ISRC", isrc="usrc17607839"),
            _track("t4", name="Fourth"),
        ]
        result, removed = deduplicate_tracks(tracks)
        self.assertEqual([t.id for t in result], ["t1", "t2", "t4"])
        self.assertEqual(removed, 2)

    def test_subtract_excluded_playlists_and_ids(self) -> None:
        candidates = [
            _track("t1", isrc="ISRC1"),
            _track("t2", isrc="ISRC2"),
            _track("t3", isrc="ISRC3"),
            _track("t4"),
        ]
        excluded = [_track("other_id", isrc="ISRC2")]
        kept, removed = subtract_tracks(
            candidates,
            excluded_tracks=excluded,
            excluded_ids=["spotify:track:t4"],
        )
        self.assertEqual([t.id for t in kept], ["t1", "t3"])
        self.assertEqual(removed, 2)

    def test_apply_filters_explicit_popularity_duration_and_limit(self) -> None:
        tracks = [
            _track("t1", explicit=True, popularity=80, duration_ms=200_000),
            _track("t2", explicit=False, popularity=40, duration_ms=150_000),
            _track("t3", explicit=False, popularity=75, duration_ms=190_000),
            _track("t4", explicit=False, popularity=90, duration_ms=400_000),
            _track("t5", explicit=False, popularity=70, duration_ms=210_000),
        ]
        cfg = FilterConfig(
            target_count=1,
            explicit_mode=ExplicitMode.EXCLUDE,
            min_popularity=50,
            max_popularity=95,
            min_duration_ms=120_000,
            max_duration_ms=300_000,
        )
        filtered, removed = apply_filters(tracks, cfg)
        self.assertEqual([t.id for t in filtered], ["t3"])
        self.assertEqual(removed, 3)  # t1 (explicit), t2 (low pop), t4 (too long)

    def test_full_curate_tracks_pipeline(self) -> None:
        candidates = [
            _track("a1", explicit=False, popularity=60),
            _track("a1", explicit=False, popularity=60),  # internal dup
            _track("a2", explicit=False, popularity=65),  # in excluded playlist
            _track("a3", explicit=False, popularity=70),  # manually dismissed
            _track("a4", explicit=True, popularity=80),   # filtered out (explicit)
            _track("a5", explicit=False, popularity=85),  # kept
        ]
        res = curate_tracks(
            candidates,
            excluded_tracks=[_track("a2")],
            dismissed_ids=["https://open.spotify.com/track/a3?si=xyz"],
            config=FilterConfig(target_count=10, explicit_mode=ExplicitMode.EXCLUDE),
        )
        self.assertEqual([t.id for t in res.tracks], ["a1", "a5"])
        self.assertEqual(res.removed_duplicates, 1)
        self.assertEqual(res.removed_excluded, 1)
        self.assertEqual(res.removed_dismissed, 1)
        self.assertEqual(res.removed_by_filters, 1)


if __name__ == "__main__":
    unittest.main()
