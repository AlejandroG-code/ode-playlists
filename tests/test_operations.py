"""Unit tests for set algebra, diff/sync, smart interleave, blacklist, and file I/O."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from lilt.spotify.blacklist import BlacklistStore
from lilt.spotify.io_formats import export_tracks_to_file, import_tracks_from_file
from lilt.spotify.models import SpotifyTrack
from lilt.spotify.operations import (
    compute_playlist_diff,
    set_difference,
    set_intersection,
    set_union,
    smart_interleave,
)


def _t(tid: str, artist: str = "A", isrc: str = "") -> SpotifyTrack:
    return SpotifyTrack(
        id=tid,
        uri=f"spotify:track:{tid}",
        name=f"Track {tid}",
        artists=(artist,),
        album="Alb",
        duration_ms=180_000,
        isrc=isrc,
    )


class TestOperations(unittest.TestCase):
    def test_set_algebra(self) -> None:
        a = [_t("1", isrc="I1"), _t("2", isrc="I2"), _t("3")]
        b = [_t("2_remaster", isrc="I2"), _t("4")]
        self.assertEqual([t.id for t in set_union([a, b])], ["1", "2", "3", "4"])
        self.assertEqual([t.id for t in set_intersection([a, b])], ["2"])
        self.assertEqual([t.id for t in set_difference(a, [b])], ["1", "3"])

    def test_diff_and_sync(self) -> None:
        existing = [_t("1"), _t("2"), _t("3")]
        desired = [_t("2"), _t("3"), _t("4")]
        diff = compute_playlist_diff(desired, existing)
        self.assertEqual([t.id for t in diff.to_add], ["4"])
        self.assertEqual([t.id for t in diff.to_remove], ["1"])
        self.assertEqual([t.id for t in diff.unchanged], ["2", "3"])

    def test_smart_interleave_spaces_artists(self) -> None:
        tracks = [_t("a1", "Joji"), _t("a2", "Joji"), _t("a3", "Joji"), _t("b1", "Frank"), _t("c1", "Nujabes")]
        ordered = smart_interleave(tracks)
        artists = [t.artists[0] for t in ordered]
        for i in range(len(artists) - 1):
            self.assertNotEqual(artists[i], artists[i + 1])

    def test_blacklist_store_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bl.json"
            bl = BlacklistStore(path)
            bl.add_track("spotify:track:t1")
            bl.add_artist("Bad Artist")

            reloaded = BlacklistStore(path)
            kept, removed = reloaded.filter_tracks([_t("t1", "Ok"), _t("t2", "bad artist"), _t("t3", "Good")])
            self.assertEqual([t.id for t in kept], ["t3"])
            self.assertEqual(removed, 2)

    def test_export_and_import_json_csv_m3u8(self) -> None:
        tracks = [_t("t1", "Joji"), _t("t2", "Radiohead")]
        with tempfile.TemporaryDirectory() as tmp:
            for ext in (".json", ".csv", ".m3u8"):
                p = Path(tmp) / f"pl{ext}"
                export_tracks_to_file(tracks, p)
                loaded = import_tracks_from_file(p)
                self.assertEqual([t.id for t in loaded], ["t1", "t2"])


if __name__ == "__main__":
    unittest.main()
