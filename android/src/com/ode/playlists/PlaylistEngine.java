package com.ode.playlists;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Queue;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Pure domain engine ported from Ode's desktop Spotify Playlist Studio:
 * deduplication (ID + ISRC), set algebra, diff/sync, smart interleave,
 * freeform setlist parsing, and persistent Never-Again blacklist.
 */
public final class PlaylistEngine {
    private static final Pattern TRACK_URL_RE =
        Pattern.compile("open\\.spotify\\.com/(?:intl-[a-z]+/)?track/([A-Za-z0-9]+)");
    private static final Pattern PREFIX_RE =
        Pattern.compile("^\\s*(?:\\d+[.)\\-:]\\s*|[-*•]\\s*)");
    private static final Pattern TIMESTAMP_RE =
        Pattern.compile("\\b\\d{1,2}:\\d{2}(?::\\d{2})?\\b");

    public static final String[] RANDOM_FALLBACK_QUERIES = {
        "indie chill",
        "late night r&b",
        "alternative electronic",
        "dream pop",
        "neo soul",
        "lo-fi beats",
        "synthwave",
        "ambient acoustic",
        "funk groove",
        "alt rock"
    };

    private PlaylistEngine() {}

    public static String normalizeTrackId(String value) {
        if (value == null) return "";
        String raw = value.trim();
        if (raw.isEmpty()) return "";
        if (raw.startsWith("spotify:track:")) {
            return raw.substring("spotify:track:".length()).trim();
        }
        Matcher m = TRACK_URL_RE.matcher(raw);
        if (m.find()) {
            return m.group(1).trim();
        }
        int q = raw.indexOf('?');
        if (q >= 0) raw = raw.substring(0, q);
        return raw.trim();
    }

    public static List<String> trackIdentityKeys(Models.Track track) {
        List<String> keys = new ArrayList<>(2);
        String tid = normalizeTrackId(track.id.isEmpty() ? track.uri : track.id);
        if (!tid.isEmpty()) keys.add("id:" + tid);
        if (!track.isrc.isEmpty()) keys.add("isrc:" + track.isrc.toUpperCase(Locale.ROOT));
        return keys;
    }

    public static List<Models.Track> deduplicate(List<Models.Track> tracks, int[] removedOut) {
        Set<String> seen = new HashSet<>();
        List<Models.Track> unique = new ArrayList<>();
        int removed = 0;
        for (Models.Track t : tracks) {
            List<String> keys = trackIdentityKeys(t);
            if (keys.isEmpty()) {
                removed++;
                continue;
            }
            boolean dup = false;
            for (String k : keys) {
                if (seen.contains(k)) {
                    dup = true;
                    break;
                }
            }
            if (dup) {
                removed++;
                continue;
            }
            seen.addAll(keys);
            unique.add(t);
        }
        if (removedOut != null && removedOut.length > 0) removedOut[0] = removed;
        return unique;
    }

    public static List<Models.Track> subtract(
        List<Models.Track> candidates,
        List<Models.Track> excludedTracks,
        Set<String> excludedIds,
        int[] removedOut
    ) {
        Set<String> blocked = new HashSet<>();
        if (excludedTracks != null) {
            for (Models.Track t : excludedTracks) {
                blocked.addAll(trackIdentityKeys(t));
            }
        }
        if (excludedIds != null) {
            for (String raw : excludedIds) {
                String tid = normalizeTrackId(raw);
                if (!tid.isEmpty()) blocked.add("id:" + tid);
            }
        }
        List<Models.Track> kept = new ArrayList<>();
        int removed = 0;
        for (Models.Track t : candidates) {
            boolean hit = false;
            for (String k : trackIdentityKeys(t)) {
                if (blocked.contains(k)) {
                    hit = true;
                    break;
                }
            }
            if (hit) {
                removed++;
            } else {
                kept.add(t);
            }
        }
        if (removedOut != null && removedOut.length > 0) removedOut[0] = removed;
        return kept;
    }

    public static Models.ProposalBundle curateWithReserve(
        List<Models.Track> candidates,
        List<Models.Track> excludedTracks,
        Set<String> dismissedIds,
        BlacklistStore blacklist,
        Models.FilterConfig config
    ) {
        Models.FilterConfig cfg = config == null ? new Models.FilterConfig(30, Models.ExplicitMode.ANY) : config;

        List<Models.Track> pool = candidates == null ? Collections.emptyList() : candidates;
        if (blacklist != null) {
            pool = blacklist.filterTracks(pool);
        }

        int[] dupCnt = new int[1];
        List<Models.Track> deduped = deduplicate(pool, dupCnt);

        int[] exclCnt = new int[1];
        List<Models.Track> afterExcl = subtract(deduped, excludedTracks, null, exclCnt);

        int[] dismCnt = new int[1];
        List<Models.Track> afterDism = subtract(afterExcl, null, dismissedIds, dismCnt);

        List<Models.Track> passed = new ArrayList<>();
        int filtRemoved = 0;
        for (Models.Track t : afterDism) {
            if (cfg.explicitMode == Models.ExplicitMode.EXCLUDE && t.explicit) {
                filtRemoved++;
                continue;
            }
            if (cfg.explicitMode == Models.ExplicitMode.ALLOW_ONLY && !t.explicit) {
                filtRemoved++;
                continue;
            }
            passed.add(t);
        }

        int target = Math.max(1, cfg.targetCount);
        List<Models.Track> primary;
        List<Models.Track> reserve;
        if (passed.size() > target) {
            primary = new ArrayList<>(passed.subList(0, target));
            reserve = new ArrayList<>(passed.subList(target, Math.min(passed.size(), target * 3)));
        } else {
            primary = passed;
            reserve = new ArrayList<>();
        }

        Models.CurationResult cur = new Models.CurationResult(
            primary, dupCnt[0], exclCnt[0], dismCnt[0], filtRemoved
        );
        return new Models.ProposalBundle(cur, reserve);
    }

    // ── Set Algebra ──────────────────────────────────────────────────────────

    public static List<Models.Track> setUnion(List<List<Models.Track>> groups) {
        List<Models.Track> combined = new ArrayList<>();
        for (List<Models.Track> g : groups) combined.addAll(g);
        return deduplicate(combined, null);
    }

    public static List<Models.Track> setIntersection(List<List<Models.Track>> groups) {
        if (groups == null || groups.isEmpty()) return new ArrayList<>();
        List<Models.Track> first = deduplicate(groups.get(0), null);
        if (groups.size() == 1) return first;

        List<Set<String>> otherSets = new ArrayList<>();
        for (int i = 1; i < groups.size(); i++) {
            Set<String> ks = new HashSet<>();
            for (Models.Track t : groups.get(i)) ks.addAll(trackIdentityKeys(t));
            otherSets.add(ks);
        }

        List<Models.Track> out = new ArrayList<>();
        for (Models.Track t : first) {
            List<String> tKeys = trackIdentityKeys(t);
            boolean inAll = true;
            for (Set<String> ks : otherSets) {
                boolean match = false;
                for (String k : tKeys) {
                    if (ks.contains(k)) {
                        match = true;
                        break;
                    }
                }
                if (!match) {
                    inAll = false;
                    break;
                }
            }
            if (inAll) out.add(t);
        }
        return out;
    }

    public static List<Models.Track> setDifference(List<Models.Track> primary, List<List<Models.Track>> subtractGroups) {
        Set<String> blocked = new HashSet<>();
        for (List<Models.Track> g : subtractGroups) {
            for (Models.Track t : g) blocked.addAll(trackIdentityKeys(t));
        }
        List<Models.Track> uniquePrimary = deduplicate(primary, null);
        List<Models.Track> out = new ArrayList<>();
        for (Models.Track t : uniquePrimary) {
            boolean hit = false;
            for (String k : trackIdentityKeys(t)) {
                if (blocked.contains(k)) {
                    hit = true;
                    break;
                }
            }
            if (!hit) out.add(t);
        }
        return out;
    }

    // ── Diff & Sync ──────────────────────────────────────────────────────────

    public static Models.PlaylistDiff computeDiff(List<Models.Track> desired, List<Models.Track> existing) {
        Set<String> existingKeys = new HashSet<>();
        for (Models.Track t : existing) existingKeys.addAll(trackIdentityKeys(t));

        Set<String> desiredKeys = new HashSet<>();
        for (Models.Track t : desired) desiredKeys.addAll(trackIdentityKeys(t));

        List<Models.Track> toAdd = new ArrayList<>();
        List<Models.Track> unchanged = new ArrayList<>();
        for (Models.Track t : desired) {
            boolean exists = false;
            for (String k : trackIdentityKeys(t)) {
                if (existingKeys.contains(k)) {
                    exists = true;
                    break;
                }
            }
            if (exists) unchanged.add(t);
            else toAdd.add(t);
        }

        List<Models.Track> toRemove = new ArrayList<>();
        for (Models.Track t : existing) {
            boolean wanted = false;
            for (String k : trackIdentityKeys(t)) {
                if (desiredKeys.contains(k)) {
                    wanted = true;
                    break;
                }
            }
            if (!wanted) toRemove.add(t);
        }
        return new Models.PlaylistDiff(toAdd, toRemove, unchanged);
    }

    // ── Smart Interleave (Anti-repetition ordering) ──────────────────────────

    private static final class ArtistBucket {
        final String key;
        final Queue<Models.Track> queue;
        ArtistBucket(String key, Queue<Models.Track> queue) {
            this.key = key;
            this.queue = queue;
        }
    }

    public static List<Models.Track> smartInterleave(List<Models.Track> tracks) {
        if (tracks == null || tracks.size() <= 2) {
            return tracks == null ? new ArrayList<>() : new ArrayList<>(tracks);
        }
        Map<String, Queue<Models.Track>> buckets = new LinkedHashMap<>();
        for (Models.Track t : tracks) {
            String key = (t.artists != null && !t.artists.isEmpty())
                ? t.artists.get(0).trim().toLowerCase(Locale.ROOT)
                : t.id;
            buckets.computeIfAbsent(key, k -> new LinkedList<>()).add(t);
        }

        PriorityQueue<ArtistBucket> heap = new PriorityQueue<>(
            (a, b) -> {
                int cmp = Integer.compare(b.queue.size(), a.queue.size());
                return cmp != 0 ? cmp : a.key.compareTo(b.key);
            }
        );
        for (Map.Entry<String, Queue<Models.Track>> e : buckets.entrySet()) {
            heap.add(new ArtistBucket(e.getKey(), e.getValue()));
        }

        List<Models.Track> ordered = new ArrayList<>(tracks.size());
        ArtistBucket prev = null;
        while (!heap.isEmpty()) {
            ArtistBucket cur = heap.poll();
            Models.Track nextTrack = cur.queue.poll();
            if (nextTrack != null) ordered.add(nextTrack);
            if (prev != null && !prev.queue.isEmpty()) {
                heap.add(prev);
            }
            prev = cur.queue.isEmpty() ? null : cur;
        }
        if (prev != null) {
            while (!prev.queue.isEmpty()) ordered.add(prev.queue.poll());
        }
        return ordered;
    }

    // ── Freeform Setlist Parsing ─────────────────────────────────────────────

    public static List<String> parseFreeformLines(String rawText) {
        List<String> queries = new ArrayList<>();
        if (rawText == null || rawText.trim().isEmpty()) return queries;
        String[] lines = rawText.split("\\r?\\n");
        for (String rawLine : lines) {
            String line = PREFIX_RE.matcher(rawLine).replaceFirst("").trim();
            line = TIMESTAMP_RE.matcher(line).replaceAll("");
            line = trimEdges(line, " \t-–—");
            if (line.length() >= 2) queries.add(line);
        }
        return queries;
    }

    public static List<String> parseCsvTokens(String rawText) {
        List<String> tokens = new ArrayList<>();
        if (rawText == null || rawText.trim().isEmpty()) return tokens;
        String normalized = rawText.replace('\n', ',');
        for (String part : normalized.split(",")) {
            String p = part.trim();
            if (!p.isEmpty()) tokens.add(p);
        }
        return tokens;
    }

    private static String trimEdges(String s, String chars) {
        int start = 0;
        int end = s.length();
        while (start < end && chars.indexOf(s.charAt(start)) >= 0) start++;
        while (end > start && chars.indexOf(s.charAt(end - 1)) >= 0) end--;
        return s.substring(start, end);
    }

    // ── Persistent Never-Again Blacklist ─────────────────────────────────────

    public static final class BlacklistStore {
        private static final String PREFS = "ode_blacklist_prefs";
        private static final String KEY_TRACKS = "track_ids";
        private static final String KEY_ARTISTS = "artists";

        private final SharedPreferences prefs;
        private final Set<String> trackIds;
        private final Set<String> artists;

        public BlacklistStore(Context context) {
            this.prefs = context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            this.trackIds = new HashSet<>(prefs.getStringSet(KEY_TRACKS, Collections.emptySet()));
            this.artists = new HashSet<>(prefs.getStringSet(KEY_ARTISTS, Collections.emptySet()));
        }

        private void save() {
            prefs.edit()
                .putStringSet(KEY_TRACKS, new HashSet<>(trackIds))
                .putStringSet(KEY_ARTISTS, new HashSet<>(artists))
                .commit();
        }

        public void addTrack(String trackIdOrUri) {
            String tid = normalizeTrackId(trackIdOrUri);
            if (!tid.isEmpty()) {
                trackIds.add(tid);
                save();
            }
        }

        public void addArtist(String artistName) {
            if (artistName == null) return;
            String clean = artistName.trim().toLowerCase(Locale.ROOT);
            if (!clean.isEmpty()) {
                artists.add(clean);
                save();
            }
        }

        public void removeTrack(String trackId) {
            if (trackIds.remove(trackId)) save();
        }

        public void removeArtist(String artistLower) {
            if (artists.remove(artistLower)) save();
        }

        public void clear() {
            trackIds.clear();
            artists.clear();
            save();
        }

        public List<String> getTrackIds() {
            List<String> list = new ArrayList<>(trackIds);
            Collections.sort(list);
            return list;
        }

        public List<String> getArtists() {
            List<String> list = new ArrayList<>(artists);
            Collections.sort(list);
            return list;
        }

        public int totalCount() {
            return trackIds.size() + artists.size();
        }

        public boolean isBlocked(Models.Track track) {
            String tid = normalizeTrackId(track.id.isEmpty() ? track.uri : track.id);
            if (!tid.isEmpty() && trackIds.contains(tid)) return true;
            if (track.artists != null) {
                for (String a : track.artists) {
                    if (artists.contains(a.trim().toLowerCase(Locale.ROOT))) return true;
                }
            }
            return false;
        }

        public List<Models.Track> filterTracks(List<Models.Track> tracks) {
            List<Models.Track> kept = new ArrayList<>();
            for (Models.Track t : tracks) {
                if (!isBlocked(t)) kept.add(t);
            }
            return kept;
        }
    }
}
