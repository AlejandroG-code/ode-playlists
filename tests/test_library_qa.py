import tempfile
import unittest
from pathlib import Path

from lilt.spotify.library_qa import IndexedPlaylist, LibraryIndex, query_library
from lilt.spotify.models import SpotifyTrack


def _sample_index() -> LibraryIndex:
    t1 = SpotifyTrack(id="1", uri="spotify:track:1", name="BIRDS OF A FEATHER", artists=("Billie Eilish",), album="HIT ME HARD AND SOFT", duration_ms=210000)
    t2 = SpotifyTrack(id="2", uri="spotify:track:2", name="bad guy", artists=("Billie Eilish",), album="WHEN WE ALL FALL ASLEEP", duration_ms=194000)
    t3 = SpotifyTrack(id="3", uri="spotify:track:3", name="Tití Me Preguntó", artists=("Bad Bunny",), album="Un Verano Sin Ti", duration_ms=243000)
    return LibraryIndex(
        [
            IndexedPlaylist(id="p1", name="Chill", tracks=(t1, t2)),
            IndexedPlaylist(id="p2", name="Gym", tracks=(t2, t3)),
        ]
    )


class TestLibraryQA(unittest.TestCase):
    def test_query_artist_spanish_natural_language(self) -> None:
        idx = _sample_index()
        res = query_library("Dame todas las canciones que tenga de Billie Eilish porfa", idx)
        self.assertEqual(len(res.matches), 2)
        names = [m.track.name for m in res.matches]
        self.assertEqual(names, ["BIRDS OF A FEATHER", "bad guy"])
        bad_guy = next(m for m in res.matches if m.track.name == "bad guy")
        self.assertEqual(bad_guy.playlists, ("Chill", "Gym"))

    def test_query_scoped_to_playlist(self) -> None:
        idx = _sample_index()
        res = query_library("Canciones de Billie Eilish en la playlist Gym", idx)
        self.assertEqual(len(res.matches), 1)
        self.assertEqual(res.matches[0].track.name, "bad guy")

    def test_query_artists_and_playlists(self) -> None:
        idx = _sample_index()
        res_artists = query_library("¿Qué artistas tengo?", idx)
        self.assertEqual(len(res_artists.artists), 2)
        self.assertEqual(res_artists.artists[0].artist, "Billie Eilish")
        self.assertEqual(res_artists.artists[0].track_count, 2)

        res_pls = query_library("¿Qué playlists tengo?", idx)
        self.assertEqual(len(res_pls.playlists), 2)

    def test_save_and_load_cache(self) -> None:
        idx = _sample_index()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "library_index.json"
            idx.save(p)
            loaded = LibraryIndex.load(p)
            self.assertEqual(len(loaded.playlists), 2)
            self.assertEqual(loaded.total_tracks, 4)
            self.assertEqual(loaded.unique_artist_count, 2)


if __name__ == "__main__":
    unittest.main()
