"""Unit tests for multi-profile Spotify auth paths and SmartPreset persistence."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from lilt.spotify.auth import list_profiles, session_path_for_profile
from lilt.spotify.presets import PresetStore, SmartPreset


class TestProfilesAndPresets(unittest.TestCase):
    def test_profile_session_paths_and_discovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(session_path_for_profile("default", root), root / "spotify_session.json")
            dj_path = session_path_for_profile("DJ Set!", root)
            self.assertEqual(dj_path, root / "spotify_session_djset.json")
            dj_path.write_text("{}", encoding="utf-8")
            self.assertEqual(list_profiles(root), ["default", "djset"])

    def test_preset_store_roundtrip_and_delete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store_path = Path(tmp) / "presets.json"
            store = PresetStore(store_path)
            preset = SmartPreset(
                name="Mix Semanal",
                kind="combine",
                source_playlist_ids=["p1", "p2"],
                excluded_playlist_ids=["p3"],
                set_operation="union",
                interleave=True,
                target_count=50,
                export_mode="sync",
                target_playlist_id="p_target",
            )
            store.upsert(preset)

            reloaded = PresetStore(store_path)
            self.assertEqual(reloaded.list_names(), ["Mix Semanal"])
            got = reloaded.get("Mix Semanal")
            self.assertIsNotNone(got)
            assert got is not None
            self.assertEqual(got.source_playlist_ids, ["p1", "p2"])
            self.assertTrue(got.interleave)

            reloaded.delete("Mix Semanal")
            self.assertEqual(PresetStore(store_path).list_names(), [])


if __name__ == "__main__":
    unittest.main()
