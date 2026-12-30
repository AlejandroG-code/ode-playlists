"""Smart free-text / setlist resolver (Artist - Song lines -> SpotifyTrack)."""

from __future__ import annotations

import re
from typing import Callable

from .client import SpotifyClient
from .curator import deduplicate_tracks
from .models import SpotifyTrack

_PREFIX_RE = re.compile(r"^\s*(?:\d+[\.\)\-:]\s*|[-*•]\s*)")
_TIMESTAMP_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")


def parse_freeform_lines(raw_text: str) -> list[str]:
    """Clean numbered/bulleted setlists or plain-text track lists into search queries."""
    queries: list[str] = []
    for raw_line in (raw_text or "").splitlines():
        line = _PREFIX_RE.sub("", raw_line).strip()
        line = _TIMESTAMP_RE.sub("", line).strip(" -–—\t")
        if len(line) >= 2:
            queries.append(line)
    return queries


def resolve_freeform_tracks(
    client: SpotifyClient,
    raw_text: str,
    *,
    on_progress: Callable[[str], None] | None = None,
) -> tuple[list[SpotifyTrack], list[str]]:
    """Resolve each line of free-form text to its best Spotify track match."""
    queries = parse_freeform_lines(raw_text)
    matched: list[SpotifyTrack] = []
    unmatched: list[str] = []

    for idx, query in enumerate(queries, start=1):
        if on_progress:
            on_progress(f"Resolviendo {idx}/{len(queries)}: {query}...")
        hits = client.search_tracks(query, limit=1)
        if hits:
            matched.append(hits[0])
        else:
            unmatched.append(query)

    unique, _ = deduplicate_tracks(matched)
    return unique, unmatched
