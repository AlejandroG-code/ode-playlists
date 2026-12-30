package com.ode.playlists;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

public final class Models {
    public enum ExplicitMode {
        ANY,
        EXCLUDE,
        ALLOW_ONLY
    }

    public static final class FilterConfig {
        public final int targetCount;
        public final ExplicitMode explicitMode;

        public FilterConfig(int targetCount, ExplicitMode explicitMode) {
            this.targetCount = Math.max(1, targetCount);
            this.explicitMode = explicitMode == null ? ExplicitMode.ANY : explicitMode;
        }
    }

    public static final class Track {
        public final String id;
        public final String uri;
        public final String name;
        public final List<String> artists;
        public final String album;
        public final int durationMs;
        public final boolean explicit;
        public final int popularity;
        public final String isrc;

        public Track(String id, String uri, String name, List<String> artists, String album, int durationMs) {
            this(id, uri, name, artists, album, durationMs, false, 0, "");
        }

        public Track(
            String id,
            String uri,
            String name,
            List<String> artists,
            String album,
            int durationMs,
            boolean explicit,
            int popularity,
            String isrc
        ) {
            this.id = id == null ? "" : id;
            this.uri = uri == null ? "" : uri;
            this.name = name == null ? "" : name;
            this.artists = artists == null ? new ArrayList<>() : artists;
            this.album = album == null ? "" : album;
            this.durationMs = Math.max(0, durationMs);
            this.explicit = explicit;
            this.popularity = Math.max(0, Math.min(100, popularity));
            this.isrc = isrc == null ? "" : isrc.trim().toUpperCase(Locale.ROOT);
        }

        public String artistsDisplay() {
            if (artists == null || artists.isEmpty()) return "Artista desconocido";
            return String.join(", ", artists);
        }

        public String durationDisplay() {
            int sec = Math.max(0, durationMs / 1000);
            return String.format(Locale.US, "%d:%02d", sec / 60, sec % 60);
        }

        public JSONObject toJson() throws Exception {
            JSONObject obj = new JSONObject();
            obj.put("id", id);
            obj.put("uri", uri);
            obj.put("name", name);
            JSONArray arr = new JSONArray();
            for (String a : artists) arr.put(a);
            obj.put("artists", arr);
            obj.put("album", album);
            obj.put("duration_ms", durationMs);
            obj.put("explicit", explicit);
            obj.put("popularity", popularity);
            obj.put("isrc", isrc);
            return obj;
        }

        public static Track fromJson(JSONObject obj) {
            if (obj == null) return null;
            String id = obj.optString("id", "").trim();
            String uri = obj.optString("uri", "").trim();
            if (id.isEmpty() && uri.startsWith("spotify:track:")) {
                id = uri.substring("spotify:track:".length());
            }
            String name = obj.optString("name", "").trim();
            if (id.isEmpty() || name.isEmpty()) return null;
            if (uri.isEmpty()) uri = "spotify:track:" + id;
            List<String> artists = new ArrayList<>();
            JSONArray arr = obj.optJSONArray("artists");
            if (arr != null) {
                for (int i = 0; i < arr.length(); i++) {
                    String a = arr.optString(i, "").trim();
                    if (!a.isEmpty()) artists.add(a);
                }
            }
            return new Track(
                id,
                uri,
                name,
                artists,
                obj.optString("album", ""),
                obj.optInt("duration_ms", 0),
                obj.optBoolean("explicit", false),
                obj.optInt("popularity", 0),
                obj.optString("isrc", "")
            );
        }

        /** Parse a Spotify Web API track object (from either `item`, `track`, or album track). */
        public static Track fromSpotifyApi(JSONObject tr) {
            return fromSpotifyApi(tr, "");
        }

        public static Track fromSpotifyApi(JSONObject tr, String fallbackAlbumName) {
            if (tr == null) return null;
            String type = tr.optString("type", "");
            if (!type.isEmpty() && !"track".equals(type)) return null;
            if (tr.optBoolean("is_local", false)) return null;

            String id = tr.optString("id", "").trim();
            String uri = tr.optString("uri", "").trim();
            if (id.isEmpty() && uri.startsWith("spotify:track:")) {
                id = uri.substring("spotify:track:".length());
            }
            String name = tr.optString("name", "").trim();
            if (id.isEmpty() || name.isEmpty()) return null;
            if (uri.isEmpty()) uri = "spotify:track:" + id;

            List<String> artists = new ArrayList<>();
            JSONArray aArr = tr.optJSONArray("artists");
            if (aArr != null) {
                for (int j = 0; j < aArr.length(); j++) {
                    JSONObject aObj = aArr.optJSONObject(j);
                    if (aObj != null) {
                        String an = aObj.optString("name", "").trim();
                        if (!an.isEmpty()) artists.add(an);
                    }
                }
            }
            JSONObject alb = tr.optJSONObject("album");
            String albumName = alb != null ? alb.optString("name", "").trim() : "";
            if (albumName.isEmpty() && fallbackAlbumName != null) {
                albumName = fallbackAlbumName.trim();
            }
            int dur = tr.optInt("duration_ms", 0);
            boolean explicit = tr.optBoolean("explicit", false);
            int pop = tr.optInt("popularity", 0);
            JSONObject extIds = tr.optJSONObject("external_ids");
            String isrc = extIds != null ? extIds.optString("isrc", "").trim() : "";
            return new Track(id, uri, name, artists, albumName, dur, explicit, pop, isrc);
        }
    }

    public static final class Playlist {
        public final String id;
        public final String name;
        public final List<Track> tracks;
        public final boolean restricted;

        public Playlist(String id, String name, List<Track> tracks) {
            this(id, name, tracks, false);
        }

        public Playlist(String id, String name, List<Track> tracks, boolean restricted) {
            this.id = id == null ? "" : id;
            this.name = (name == null || name.trim().isEmpty()) ? "Sin nombre" : name.trim();
            this.tracks = tracks == null ? new ArrayList<>() : tracks;
            this.restricted = restricted;
        }

        public JSONObject toJson() throws Exception {
            JSONObject obj = new JSONObject();
            obj.put("id", id);
            obj.put("name", name);
            obj.put("restricted", restricted);
            JSONArray arr = new JSONArray();
            for (Track t : tracks) arr.put(t.toJson());
            obj.put("tracks", arr);
            return obj;
        }

        public static Playlist fromJson(JSONObject obj) {
            String id = obj.optString("id", "");
            String name = obj.optString("name", "Sin nombre");
            boolean restricted = obj.optBoolean("restricted", false);
            List<Track> tracks = new ArrayList<>();
            JSONArray arr = obj.optJSONArray("tracks");
            if (arr != null) {
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject item = arr.optJSONObject(i);
                    if (item != null) {
                        Track t = Track.fromJson(item);
                        if (t != null) tracks.add(t);
                    }
                }
            }
            return new Playlist(id, name, tracks, restricted);
        }
    }

    public static final class SyncResult {
        public final List<Playlist> playlists;
        public final int restrictedCount;
        public final int likedCount;

        public SyncResult(List<Playlist> playlists, int restrictedCount, int likedCount) {
            this.playlists = playlists;
            this.restrictedCount = restrictedCount;
            this.likedCount = likedCount;
        }
    }

    public static final class CurationResult {
        public final List<Track> tracks;
        public final int removedDuplicates;
        public final int removedExcluded;
        public final int removedDismissed;
        public final int removedByFilters;

        public CurationResult(
            List<Track> tracks,
            int removedDuplicates,
            int removedExcluded,
            int removedDismissed,
            int removedByFilters
        ) {
            this.tracks = tracks;
            this.removedDuplicates = removedDuplicates;
            this.removedExcluded = removedExcluded;
            this.removedDismissed = removedDismissed;
            this.removedByFilters = removedByFilters;
        }
    }

    public static final class ProposalBundle {
        public final CurationResult curation;
        public final List<Track> reserveTracks;

        public ProposalBundle(CurationResult curation, List<Track> reserveTracks) {
            this.curation = curation;
            this.reserveTracks = reserveTracks == null ? new ArrayList<>() : reserveTracks;
        }
    }

    public static final class PlaylistDiff {
        public final List<Track> toAdd;
        public final List<Track> toRemove;
        public final List<Track> unchanged;

        public PlaylistDiff(List<Track> toAdd, List<Track> toRemove, List<Track> unchanged) {
            this.toAdd = toAdd;
            this.toRemove = toRemove;
            this.unchanged = unchanged;
        }
    }

    public static final class ExportReport {
        public final String playlistName;
        public final String mode;
        public final int addedCount;
        public final int skippedCount;
        public final int removedCount;
        public final boolean dryRun;

        public ExportReport(String playlistName, String mode, int addedCount, int skippedCount, int removedCount, boolean dryRun) {
            this.playlistName = playlistName;
            this.mode = mode;
            this.addedCount = addedCount;
            this.skippedCount = skippedCount;
            this.removedCount = removedCount;
            this.dryRun = dryRun;
        }
    }

    public static final class ResolveResult {
        public final List<Track> matched;
        public final List<String> unmatched;

        public ResolveResult(List<Track> matched, List<String> unmatched) {
            this.matched = matched == null ? Collections.emptyList() : matched;
            this.unmatched = unmatched == null ? Collections.emptyList() : unmatched;
        }
    }

    public static final class TrackMatch {
        public final Track track;
        public final List<String> playlists;

        public TrackMatch(Track track, List<String> playlists) {
            this.track = track;
            this.playlists = playlists;
        }
    }

    public static final class ArtistCount {
        public final String artist;
        public final int trackCount;
        public final List<String> playlists;

        public ArtistCount(String artist, int trackCount, List<String> playlists) {
            this.artist = artist;
            this.trackCount = trackCount;
            this.playlists = playlists;
        }
    }

    public static final class PlaylistCount {
        public final String id;
        public final String name;
        public final int trackCount;
        public final boolean restricted;

        public PlaylistCount(String id, String name, int trackCount, boolean restricted) {
            this.id = id;
            this.name = name;
            this.trackCount = trackCount;
            this.restricted = restricted;
        }
    }

    public static final class QueryResult {
        public final String summary;
        public final List<TrackMatch> matches;
        public final List<ArtistCount> artists;
        public final List<PlaylistCount> playlists;

        public QueryResult(String summary, List<TrackMatch> matches, List<ArtistCount> artists, List<PlaylistCount> playlists) {
            this.summary = summary;
            this.matches = matches;
            this.artists = artists;
            this.playlists = playlists;
        }

        public String copyableText() {
            StringBuilder sb = new StringBuilder();
            if (!matches.isEmpty()) {
                for (TrackMatch m : matches) {
                    if (sb.length() > 0) sb.append('\n');
                    sb.append(m.track.name).append(" — ").append(m.track.artistsDisplay());
                    if (!m.playlists.isEmpty()) {
                        sb.append(" [").append(String.join(", ", m.playlists)).append(']');
                    }
                }
                return sb.toString();
            }
            if (!artists.isEmpty()) {
                for (ArtistCount a : artists) {
                    if (sb.length() > 0) sb.append('\n');
                    sb.append(a.artist).append(" (").append(a.trackCount).append(')');
                }
                return sb.toString();
            }
            if (!playlists.isEmpty()) {
                for (PlaylistCount p : playlists) {
                    if (sb.length() > 0) sb.append('\n');
                    sb.append(p.name);
                    if (p.restricted && p.trackCount == 0) {
                        sb.append(" (restringida por Spotify)");
                    } else {
                        sb.append(" (").append(p.trackCount).append(" canciones)");
                    }
                }
                return sb.toString();
            }
            return summary;
        }
    }
}
