"""Unit tests for Ode playlist cover art generator and free-text Smart Resolver."""

from __future__ import annotations

import unittest

from lilt.spotify.cover import generate_playlist_cover_jpeg
from lilt.spotify.resolver import parse_freeform_lines


class TestCoverAndResolver(unittest.TestCase):
    def test_generate_cover_jpeg_valid_and_under_256kb(self) -> None:
        jpeg = generate_playlist_cover_jpeg("Late Night Mix", "CURATED WITH ODE")
        self.assertTrue(jpeg.startswith(b"\xff\xd8\xff"))  # JPEG magic bytes
        self.assertLess(len(jpeg), 256 * 1024)

    def test_parse_freeform_lines_strips_numbers_bullets_and_timestamps(self) -> None:
        raw = """
        1. Joji - SLOW DANCING IN THE DARK 3:29
        - Radiohead - Nude
        • Frank Ocean - Nights 05:07

        """
        parsed = parse_freeform_lines(raw)
        self.assertEqual(
            parsed,
            [
                "Joji - SLOW DANCING IN THE DARK",
                "Radiohead - Nude",
                "Frank Ocean - Nights",
            ],
        )


if __name__ == "__main__":
    unittest.main()
