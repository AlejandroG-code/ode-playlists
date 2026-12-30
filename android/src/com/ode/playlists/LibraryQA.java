package com.ode.playlists;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class LibraryQA {
    private static final String[] PLAYLIST_TRIGGERS = {
        "que playlists", "cuales playlists", "mis playlists", "lista de playlists",
        "todas mis playlists", "what playlists", "my playlists", "list playlists"
    };

    private static final String[] ARTIST_TRIGGERS = {
        "que artistas", "cuales artistas", "mis artistas", "lista de artistas",
        "todos los artistas", "what artists", "my artists", "list artists", "all artists"
    };

    private static final String[] PLAYLIST_SCOPE_PATTERNS = {
        "en la playlist ", "en mi playlist ", "de la playlist ", "en playlist ",
        "in the playlist ", "in my playlist ", "from playlist ", "in playlist "
    };

    private static final String[] LEAD_INS = {
        "dame todas las canciones que tenga de ",
        "dame todas las canciones que tengo de ",
        "dame las canciones que tenga de ",
        "dame las canciones que tengo de ",
        "dame todas las canciones de ",
        "dame las canciones de ",
        "dame canciones de ",
        "muestrame todas las canciones de ",
        "muestrame las canciones de ",
        "muestrame canciones de ",
        "que canciones tengo de ",
        "que canciones tenga de ",
        "que canciones hay de ",
        "cuales canciones tengo de ",
        "cuantas canciones tengo de ",
        "cuantas canciones tenga de ",
        "cuantas canciones hay de ",
        "todas las canciones de ",
        "las canciones de ",
        "canciones de ",
        "cancion de ",
        "buscar canciones de ",
        "busca canciones de ",
        "buscar ",
        "busca ",
        "give me all the songs i have by ",
        "give me all songs i have by ",
        "give me all songs by ",
        "give me songs by ",
        "show me all songs by ",
        "show me songs by ",
        "what songs do i have by ",
        "how many songs do i have by ",
        "all songs by ",
        "songs by ",
        "songs from ",
        "tracks by ",
        "search ",
        "find "
    };

    private static final String[] SUFFIXES = {
        " porfa", " por favor", " please", " pls"
    };

    public static String normalize(String text) {
        if (text == null) return "";
        String decomposed = Normalizer.normalize(text.trim().toLowerCase(Locale.ROOT), Normalizer.Form.NFD);
        StringBuilder sb = new StringBuilder(decomposed.length());
        for (int i = 0; i < decomposed.length(); i++) {
            char c = decomposed.charAt(i);
            if (Character.getType(c) != Character.NON_SPACING_MARK) {
                sb.append(c);
            }
        }
        return sb.toString();
    }

    private static String stripPunct(String text) {
        if (text == null) return "";
        int start = 0;
        int end = text.length();
        String chars = " \t\n\r?¿!¡.\"'`";
        while (start < end && chars.indexOf(text.charAt(start)) >= 0) start++;
        while (end > start && chars.indexOf(text.charAt(end - 1)) >= 0) end--;
        return text.substring(start, end);
    }

    public static String extractSubject(String query) {
        String composed = Normalizer.normalize(query == null ? "" : query, Normalizer.Form.NFC);
        String text = stripPunct(composed);
        String norm = normalize(text);
        for (String prefix : LEAD_INS) {
            if (norm.startsWith(prefix) && text.length() >= prefix.length()) {
                text = text.substring(prefix.length());
                break;
            }
        }
        String normText = normalize(text);
        for (String suffix : SUFFIXES) {
            if (normText.endsWith(suffix) && text.length() >= suffix.length()) {
                text = text.substring(0, text.length() - suffix.length());
                normText = normalize(text);
            }
        }
        return stripPunct(text);
    }

    public static String topArtist(List<Models.Playlist> playlists) {
        if (playlists == null) return null;
        Map<String, String> display = new HashMap<>();
        Map<String, Integer> counts = new HashMap<>();
        for (Models.Playlist pl : playlists) {
            for (Models.Track t : pl.tracks) {
                for (String a : t.artists) {
                    String key = normalize(a);
                    if (key.isEmpty()) continue;
                    display.putIfAbsent(key, a);
                    counts.put(key, counts.getOrDefault(key, 0) + 1);
                }
            }
        }
        String best = null;
        int bestCount = 0;
        for (Map.Entry<String, Integer> e : counts.entrySet()) {
            if (e.getValue() > bestCount) {
                bestCount = e.getValue();
                best = display.get(e.getKey());
            }
        }
        return best;
    }

    public static int uniqueArtistCount(List<Models.Playlist> playlists) {
        if (playlists == null) return 0;
        Set<String> seen = new HashSet<>();
        for (Models.Playlist pl : playlists) {
            for (Models.Track t : pl.tracks) {
                for (String a : t.artists) {
                    String key = normalize(a);
                    if (!key.isEmpty()) seen.add(key);
                }
            }
        }
        return seen.size();
    }

    public static int totalTrackCount(List<Models.Playlist> playlists) {
        if (playlists == null) return 0;
        int sum = 0;
        for (Models.Playlist pl : playlists) sum += pl.tracks.size();
        return sum;
    }

    /**
     * Rank artists by TOTAL song appearances across all user playlists
     * (so an artist appearing 200 times across playlists ranks at #1 with count 200).
     */
    public static List<Models.ArtistCount> topArtistsByPlaylistSongs(List<Models.Playlist> playlists, int limit) {
        if (playlists == null || playlists.isEmpty()) return Collections.emptyList();
        Map<String, String> display = new HashMap<>();
        Map<String, Integer> counts = new HashMap<>();
        Map<String, Set<String>> pls = new HashMap<>();
        for (Models.Playlist pl : playlists) {
            for (Models.Track t : pl.tracks) {
                for (String a : t.artists) {
                    String clean = a == null ? "" : a.trim();
                    if (clean.isEmpty()) continue;
                    String key = normalize(clean);
                    if (key.isEmpty()) continue;
                    display.putIfAbsent(key, clean);
                    counts.put(key, counts.getOrDefault(key, 0) + 1);
                    pls.computeIfAbsent(key, k -> new HashSet<>()).add(pl.name);
                }
            }
        }
        List<Models.ArtistCount> out = new ArrayList<>(display.size());
        for (Map.Entry<String, String> e : display.entrySet()) {
            List<String> plList = new ArrayList<>(pls.get(e.getKey()));
            Collections.sort(plList);
            out.add(new Models.ArtistCount(e.getValue(), counts.get(e.getKey()), plList));
        }
        out.sort(Comparator.comparingInt((Models.ArtistCount a) -> -a.trackCount)
            .thenComparing(a -> a.artist.toLowerCase(Locale.ROOT)));
        if (limit > 0 && out.size() > limit) {
            return new ArrayList<>(out.subList(0, limit));
        }
        return out;
    }

    /** Instant local autocomplete over all artists in the user's playlists (prefix matches first, then by count). */
    public static List<Models.ArtistCount> searchLocalArtists(String rawQuery, List<Models.Playlist> playlists, int limit) {
        String q = normalize(rawQuery);
        if (q.isEmpty() || playlists == null || playlists.isEmpty()) return Collections.emptyList();
        List<Models.ArtistCount> all = topArtistsByPlaylistSongs(playlists, 0);
        List<Models.ArtistCount> prefix = new ArrayList<>();
        List<Models.ArtistCount> contains = new ArrayList<>();
        for (Models.ArtistCount ac : all) {
            String na = normalize(ac.artist);
            if (na.startsWith(q)) prefix.add(ac);
            else if (na.contains(q)) contains.add(ac);
        }
        List<Models.ArtistCount> merged = new ArrayList<>(prefix.size() + contains.size());
        merged.addAll(prefix);
        merged.addAll(contains);
        if (limit > 0 && merged.size() > limit) {
            return new ArrayList<>(merged.subList(0, limit));
        }
        return merged;
    }

    public static Models.QueryResult listPlaylistsResult(List<Models.Playlist> playlists) {
        if (playlists == null || playlists.isEmpty()) {
            return new Models.QueryResult(
                "Todavía no se han leído tus playlists. Conecta Spotify y pulsa \"Leer playlists\".",
                Collections.emptyList(), Collections.emptyList(), Collections.emptyList()
            );
        }
        List<Models.PlaylistCount> pls = new ArrayList<>(playlists.size());
        int restrictedCount = 0;
        for (Models.Playlist pl : playlists) {
            if (pl.restricted && pl.tracks.isEmpty()) restrictedCount++;
            pls.add(new Models.PlaylistCount(pl.id, pl.name, pl.tracks.size(), pl.restricted));
        }
        pls.sort((a, b) -> Integer.compare(b.trackCount, a.trackCount));
        StringBuilder sb = new StringBuilder();
        sb.append("Tienes ").append(pls.size()).append(" playlist").append(pls.size() == 1 ? "" : "s")
            .append(" con ").append(totalTrackCount(playlists)).append(" canciones");
        if (restrictedCount > 0) {
            sb.append(" (").append(restrictedCount).append(" restringida")
                .append(restrictedCount == 1 ? "" : "s").append(" por Spotify)");
        }
        sb.append(":");
        return new Models.QueryResult(sb.toString(), Collections.emptyList(), Collections.emptyList(), pls);
    }

    public static Models.QueryResult tracksForPlaylist(Models.Playlist pl) {
        if (pl == null) {
            return new Models.QueryResult(
                "No se encontró la playlist seleccionada.",
                Collections.emptyList(), Collections.emptyList(), Collections.emptyList()
            );
        }
        if (pl.tracks.isEmpty()) {
            String msg = pl.restricted
                ? "Spotify restringe leer las canciones de \"" + pl.name + "\" (solo permite leer playlists propias o colaborativas en modo desarrollo)."
                : "La playlist \"" + pl.name + "\" no tiene canciones legibles.";
            return new Models.QueryResult(msg, Collections.emptyList(), Collections.emptyList(), Collections.emptyList());
        }
        List<TrackEntry> entries = new ArrayList<>(pl.tracks.size());
        for (Models.Track t : pl.tracks) {
            entries.add(new TrackEntry(t, pl.name));
        }
        List<Models.TrackMatch> matches = deduplicate(entries);
        String summary = "\"" + pl.name + "\" — " + matches.size()
            + (matches.size() == 1 ? " canción:" : " canciones:");
        return new Models.QueryResult(summary, matches, Collections.emptyList(), Collections.emptyList());
    }

    public static Models.QueryResult answer(String rawQuery, List<Models.Playlist> playlists) {
        String query = rawQuery == null ? "" : Normalizer.normalize(rawQuery.trim(), Normalizer.Form.NFC);
        if (query.isEmpty()) {
            return new Models.QueryResult(
                "Escribe una pregunta, por ejemplo: \"Dame todas las canciones que tenga de Billie Eilish\".",
                Collections.emptyList(), Collections.emptyList(), Collections.emptyList()
            );
        }
        if (playlists == null || playlists.isEmpty()) {
            return new Models.QueryResult(
                "Todavía no se han leído tus playlists. Conecta Spotify y pulsa \"Leer playlists\".",
                Collections.emptyList(), Collections.emptyList(), Collections.emptyList()
            );
        }

        String norm = normalize(query);

        // 1. List playlists
        for (String trigger : PLAYLIST_TRIGGERS) {
            if (norm.contains(trigger)) {
                return listPlaylistsResult(playlists);
            }
        }

        // 2. Optional playlist scope
        List<Models.Playlist> pool = playlists;
        String matchedPlName = null;
        String cleanedQuery = query;
        for (String pattern : PLAYLIST_SCOPE_PATTERNS) {
            int idx = norm.indexOf(pattern);
            if (idx >= 0) {
                String after = stripPunct(norm.substring(idx + pattern.length()));
                if (!after.isEmpty()) {
                    for (Models.Playlist pl : playlists) {
                        String plNorm = normalize(pl.name);
                        if (!plNorm.isEmpty() && (plNorm.contains(after) || after.contains(plNorm))) {
                            pool = Collections.singletonList(pl);
                            matchedPlName = pl.name;
                            cleanedQuery = query.substring(0, Math.min(idx, query.length())).trim();
                            break;
                        }
                    }
                }
                if (matchedPlName != null) break;
            }
        }

        String cleanNorm = normalize(cleanedQuery);

        // 3. List artists
        for (String trigger : ARTIST_TRIGGERS) {
            if (cleanNorm.contains(trigger)) {
                List<Models.ArtistCount> artists = summarizeArtists(pool);
                String scope = matchedPlName != null ? " en \"" + matchedPlName + "\"" : "";
                String summary = "Encontré " + artists.size() + " artista" + (artists.size() == 1 ? "" : "s") + scope + ":";
                return new Models.QueryResult(summary, Collections.emptyList(), artists, Collections.emptyList());
            }
        }

        // 4. Subject extraction
        String subject = extractSubject(cleanedQuery);
        String normSubject = normalize(subject);
        boolean isCount = cleanNorm.contains("cuantas") || cleanNorm.contains("cuantos") || cleanNorm.contains("how many");

        List<TrackEntry> allEntries = new ArrayList<>();
        for (Models.Playlist pl : pool) {
            for (Models.Track t : pl.tracks) {
                allEntries.add(new TrackEntry(t, pl.name));
            }
        }

        if (normSubject.isEmpty() && matchedPlName != null) {
            List<Models.TrackMatch> matches = deduplicate(allEntries);
            String summary = "La playlist \"" + matchedPlName + "\" tiene " + matches.size()
                + (matches.size() == 1 ? " canción:" : " canciones:");
            return new Models.QueryResult(summary, matches, Collections.emptyList(), Collections.emptyList());
        }

        if (normSubject.isEmpty()) {
            List<Models.TrackMatch> matches = deduplicate(allEntries);
            List<Models.TrackMatch> capped = matches.size() > 50 ? matches.subList(0, 50) : matches;
            String summary = "Tienes " + matches.size() + " canciones únicas en " + playlists.size() + " playlists.";
            return new Models.QueryResult(summary, capped, Collections.emptyList(), Collections.emptyList());
        }

        // 5. Match by artist first, then title / album / playlist
        List<TrackEntry> artistMatches = new ArrayList<>();
        for (TrackEntry e : allEntries) {
            for (String a : e.track.artists) {
                if (normalize(a).contains(normSubject)) {
                    artistMatches.add(e);
                    break;
                }
            }
        }

        List<TrackEntry> matched;
        String matchKind;
        if (!artistMatches.isEmpty()) {
            matched = artistMatches;
            matchKind = "de " + subject;
        } else {
            matched = new ArrayList<>();
            for (TrackEntry e : allEntries) {
                if (normalize(e.track.name).contains(normSubject)
                    || normalize(e.track.album).contains(normSubject)
                    || normalize(e.playlistName).contains(normSubject)) {
                    matched.add(e);
                }
            }
            matchKind = "que coinciden con \"" + subject + "\"";
        }

        List<Models.TrackMatch> deduped = deduplicate(matched);
        String scope = matchedPlName != null ? " en \"" + matchedPlName + "\"" : "";
        if (deduped.isEmpty()) {
            return new Models.QueryResult(
                "No encontré canciones " + matchKind + scope + ".",
                Collections.emptyList(), Collections.emptyList(), Collections.emptyList()
            );
        }

        String verb = isCount ? "Tienes" : "Encontré";
        String noun = deduped.size() == 1 ? "canción" : "canciones";
        String summary = verb + " " + deduped.size() + " " + noun + " " + matchKind + scope + ":";
        return new Models.QueryResult(summary, deduped, Collections.emptyList(), Collections.emptyList());
    }

    private static final class TrackEntry {
        final Models.Track track;
        final String playlistName;
        TrackEntry(Models.Track track, String playlistName) {
            this.track = track;
            this.playlistName = playlistName;
        }
    }

    private static List<Models.TrackMatch> deduplicate(List<TrackEntry> entries) {
        Map<String, Models.Track> tracks = new LinkedHashMap<>();
        Map<String, List<String>> pls = new LinkedHashMap<>();
        for (TrackEntry e : entries) {
            String key = !e.track.id.isEmpty()
                ? e.track.id
                : (normalize(e.track.artistsDisplay()) + "|" + normalize(e.track.name));
            if (!tracks.containsKey(key)) {
                tracks.put(key, e.track);
                List<String> list = new ArrayList<>();
                list.add(e.playlistName);
                pls.put(key, list);
            } else {
                List<String> list = pls.get(key);
                if (!list.contains(e.playlistName)) list.add(e.playlistName);
            }
        }
        List<Models.TrackMatch> result = new ArrayList<>(tracks.size());
        for (Map.Entry<String, Models.Track> e : tracks.entrySet()) {
            result.add(new Models.TrackMatch(e.getValue(), pls.get(e.getKey())));
        }
        return result;
    }

    private static List<Models.ArtistCount> summarizeArtists(List<Models.Playlist> playlists) {
        Map<String, String> display = new HashMap<>();
        Map<String, Set<String>> songs = new HashMap<>();
        Map<String, Set<String>> pls = new HashMap<>();
        for (Models.Playlist pl : playlists) {
            for (Models.Track t : pl.tracks) {
                for (String a : t.artists) {
                    String clean = a.trim();
                    if (clean.isEmpty()) continue;
                    String key = normalize(clean);
                    display.putIfAbsent(key, clean);
                    songs.computeIfAbsent(key, k -> new HashSet<>()).add(!t.id.isEmpty() ? t.id : normalize(t.name));
                    pls.computeIfAbsent(key, k -> new HashSet<>()).add(pl.name);
                }
            }
        }
        List<Models.ArtistCount> out = new ArrayList<>(display.size());
        for (Map.Entry<String, String> e : display.entrySet()) {
            List<String> plList = new ArrayList<>(pls.get(e.getKey()));
            Collections.sort(plList);
            out.add(new Models.ArtistCount(e.getValue(), songs.get(e.getKey()).size(), plList));
        }
        out.sort(Comparator.comparingInt((Models.ArtistCount a) -> -a.trackCount)
            .thenComparing(a -> a.artist.toLowerCase(Locale.ROOT)));
        return out;
    }
}
