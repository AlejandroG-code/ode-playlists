package com.ode.playlists;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;
import android.util.Base64;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;

public final class SpotifyApi {
    public static final String REDIRECT_URI = "odeplaylists://callback";
    private static final String SCOPES =
        "user-read-private user-library-read playlist-read-private playlist-read-collaborative playlist-modify-public playlist-modify-private";
    private static final String PREFS = "ode_spotify_prefs";
    private static final String CACHE_FILE = "library_index.json";

    public interface ProgressCallback {
        void onProgress(int current, int total, String playlistName);
    }

    public interface StatusCallback {
        void onStatus(String message);
    }

    public static final class HttpException extends Exception {
        public final int statusCode;
        public final String cleanMessage;

        public HttpException(int statusCode, String cleanMessage) {
            super("HTTP " + statusCode + ": " + cleanMessage);
            this.statusCode = statusCode;
            this.cleanMessage = cleanMessage;
        }
    }

    private final Context context;
    private final SharedPreferences prefs;

    public SpotifyApi(Context context) {
        this.context = context.getApplicationContext();
        this.prefs = this.context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    public String getClientId() {
        return prefs.getString("client_id", "").trim();
    }

    public void setClientId(String clientId) {
        prefs.edit().putString("client_id", clientId == null ? "" : clientId.trim()).commit();
    }

    public boolean isConnected() {
        return !prefs.getString("access_token", "").isEmpty() || !prefs.getString("refresh_token", "").isEmpty();
    }

    public String getDisplayName() {
        return prefs.getString("user_name", "");
    }

    public void logout() {
        prefs.edit()
            .remove("access_token")
            .remove("refresh_token")
            .remove("expires_at")
            .remove("user_id")
            .remove("user_name")
            .remove("pkce_verifier")
            .remove("oauth_state")
            .commit();
    }

    public String buildAuthUrl() throws Exception {
        String clientId = getClientId();
        if (clientId.isEmpty()) {
            throw new IllegalStateException("Ingresa tu Spotify Client ID primero.");
        }
        SecureRandom rng = new SecureRandom();
        byte[] verifierBytes = new byte[48];
        rng.nextBytes(verifierBytes);
        String verifier = Base64.encodeToString(verifierBytes, Base64.URL_SAFE | Base64.NO_WRAP | Base64.NO_PADDING);

        byte[] stateBytes = new byte[18];
        rng.nextBytes(stateBytes);
        String state = Base64.encodeToString(stateBytes, Base64.URL_SAFE | Base64.NO_WRAP | Base64.NO_PADDING);

        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        byte[] digest = sha.digest(verifier.getBytes(StandardCharsets.US_ASCII));
        String challenge = Base64.encodeToString(digest, Base64.URL_SAFE | Base64.NO_WRAP | Base64.NO_PADDING);

        prefs.edit()
            .putString("pkce_verifier", verifier)
            .putString("oauth_state", state)
            .commit();

        return Uri.parse("https://accounts.spotify.com/authorize").buildUpon()
            .appendQueryParameter("client_id", clientId)
            .appendQueryParameter("response_type", "code")
            .appendQueryParameter("redirect_uri", REDIRECT_URI)
            .appendQueryParameter("scope", SCOPES)
            .appendQueryParameter("state", state)
            .appendQueryParameter("code_challenge_method", "S256")
            .appendQueryParameter("code_challenge", challenge)
            .build()
            .toString();
    }

    public void exchangeCode(String code, String returnedState) throws Exception {
        String clientId = getClientId();
        String verifier = prefs.getString("pkce_verifier", "");
        String expectedState = prefs.getString("oauth_state", "");
        if (clientId.isEmpty() || verifier.isEmpty()) {
            throw new IllegalStateException("Sesión PKCE incompleta. Pulsa \"Conectar Spotify\" e inténtalo de nuevo.");
        }
        if (!expectedState.isEmpty() && returnedState != null && !returnedState.isEmpty()
            && !expectedState.equals(returnedState)) {
            throw new IllegalStateException("El parámetro state no coincide. Intenta conectar de nuevo.");
        }
        String body = "grant_type=authorization_code"
            + "&code=" + enc(code)
            + "&redirect_uri=" + enc(REDIRECT_URI)
            + "&client_id=" + enc(clientId)
            + "&code_verifier=" + enc(verifier);

        JSONObject tok = postForm("https://accounts.spotify.com/api/token", body);
        saveToken(tok);
        prefs.edit().remove("pkce_verifier").remove("oauth_state").apply();
        try {
            fetchCurrentUser();
        } catch (HttpException e) {
            if (e.statusCode == 403) {
                throw new IllegalStateException(
                    "Spotify rechazó tu cuenta (HTTP 403). Agrega tu correo en 'User Management' dentro de tu app en Spotify Developer Dashboard."
                );
            }
            throw e;
        }
    }

    private void saveToken(JSONObject tok) {
        String access = tok.optString("access_token", "");
        String refresh = tok.optString("refresh_token", prefs.getString("refresh_token", ""));
        long expiresIn = tok.optLong("expires_in", 3600);
        long expiresAt = System.currentTimeMillis() + (expiresIn * 1000L);
        prefs.edit()
            .putString("access_token", access)
            .putString("refresh_token", refresh)
            .putLong("expires_at", expiresAt)
            .commit();
    }

    private String ensureAccessToken(boolean forceRefresh) throws Exception {
        String access = prefs.getString("access_token", "");
        long expiresAt = prefs.getLong("expires_at", 0L);
        if (!forceRefresh && !access.isEmpty() && System.currentTimeMillis() < expiresAt - 60_000L) {
            return access;
        }
        String refresh = prefs.getString("refresh_token", "");
        String clientId = getClientId();
        if (refresh.isEmpty() || clientId.isEmpty()) {
            logout();
            throw new IllegalStateException("Sesión expirada. Vuelve a conectar Spotify.");
        }
        String body = "grant_type=refresh_token"
            + "&refresh_token=" + enc(refresh)
            + "&client_id=" + enc(clientId);
        try {
            JSONObject tok = postForm("https://accounts.spotify.com/api/token", body);
            saveToken(tok);
            String refreshed = prefs.getString("access_token", "");
            if (refreshed.isEmpty()) {
                throw new IllegalStateException("Spotify no devolvió un token válido. Vuelve a conectar.");
            }
            return refreshed;
        } catch (HttpException e) {
            if (e.statusCode == 400 || e.statusCode == 401) {
                logout();
                throw new IllegalStateException("Sesión revocada o expirada. Vuelve a conectar Spotify.");
            }
            throw e;
        }
    }

    public void fetchCurrentUser() throws Exception {
        JSONObject me = apiGet("https://api.spotify.com/v1/me");
        String id = me.optString("id", "");
        String name = me.optString("display_name", "");
        if (name.isEmpty() || "null".equals(name)) name = id;
        prefs.edit().putString("user_id", id).putString("user_name", name).commit();
    }

    // ── Library Sync ─────────────────────────────────────────────────────────

    public Models.SyncResult fetchAllPlaylists(ProgressCallback cb) throws Exception {
        List<Models.Playlist> result = new ArrayList<>();
        int restrictedCount = 0;
        int likedCount = 0;

        if (cb != null) cb.onProgress(0, 0, "Canciones que te gustan…");
        try {
            List<Models.Track> liked = fetchSavedTracks();
            if (!liked.isEmpty()) {
                likedCount = liked.size();
                result.add(new Models.Playlist("__liked__", "Canciones que te gustan", liked, false));
            }
        } catch (Exception ignored) {
        }

        List<String[]> meta = new ArrayList<>();
        String next = "https://api.spotify.com/v1/me/playlists?limit=50";
        while (next != null && !next.isEmpty() && !"null".equals(next) && meta.size() < 200) {
            JSONObject page = apiGet(next);
            JSONArray items = page.optJSONArray("items");
            if (items != null) {
                for (int i = 0; i < items.length(); i++) {
                    JSONObject item = items.optJSONObject(i);
                    if (item == null) continue;
                    String id = item.optString("id", "").trim();
                    String name = item.optString("name", "Sin nombre").trim();
                    if (!id.isEmpty()) meta.add(new String[]{id, name.isEmpty() ? "Sin nombre" : name});
                }
            }
            next = page.isNull("next") ? null : page.optString("next", null);
        }

        int total = meta.size();
        for (int i = 0; i < total; i++) {
            String plId = meta.get(i)[0];
            String plName = meta.get(i)[1];
            if (cb != null) cb.onProgress(i + 1, total, plName);
            try {
                List<Models.Track> tracks = fetchPlaylistTracks(plId, 1000);
                result.add(new Models.Playlist(plId, plName, tracks, false));
            } catch (HttpException e) {
                if (e.statusCode == 401) throw e;
                restrictedCount++;
                result.add(new Models.Playlist(plId, plName, Collections.emptyList(), true));
            } catch (Exception e) {
                restrictedCount++;
                result.add(new Models.Playlist(plId, plName, Collections.emptyList(), true));
            }
        }

        saveCache(result);
        return new Models.SyncResult(result, restrictedCount, likedCount);
    }

    private List<Models.Track> fetchSavedTracks() throws Exception {
        List<Models.Track> tracks = new ArrayList<>();
        String next = "https://api.spotify.com/v1/me/tracks?limit=50";
        while (next != null && !next.isEmpty() && !"null".equals(next) && tracks.size() < 500) {
            JSONObject page = apiGet(next);
            JSONArray items = page.optJSONArray("items");
            if (items != null) {
                for (int i = 0; i < items.length(); i++) {
                    JSONObject wrapper = items.optJSONObject(i);
                    if (wrapper == null) continue;
                    JSONObject tr = wrapper.optJSONObject("track");
                    if (tr == null) tr = wrapper.optJSONObject("item");
                    Models.Track parsed = Models.Track.fromSpotifyApi(tr);
                    if (parsed != null) tracks.add(parsed);
                }
            }
            next = page.isNull("next") ? null : page.optString("next", null);
        }
        return tracks;
    }

    public List<Models.Track> fetchPlaylistTracks(String playlistId, int maxItems) throws Exception {
        String itemsUrl = "https://api.spotify.com/v1/playlists/" + enc(playlistId) + "/items?limit=100";
        try {
            return fetchPlaylistTrackPages(itemsUrl, maxItems);
        } catch (HttpException e) {
            if (e.statusCode == 404) {
                String legacyUrl = "https://api.spotify.com/v1/playlists/" + enc(playlistId) + "/tracks?limit=100";
                return fetchPlaylistTrackPages(legacyUrl, maxItems);
            }
            throw e;
        }
    }

    private List<Models.Track> fetchPlaylistTrackPages(String startUrl, int maxItems) throws Exception {
        List<Models.Track> tracks = new ArrayList<>();
        String next = startUrl;
        while (next != null && !next.isEmpty() && !"null".equals(next) && tracks.size() < maxItems) {
            JSONObject page = apiGet(next);
            JSONArray items = page.optJSONArray("items");
            if (items != null) {
                for (int i = 0; i < items.length(); i++) {
                    JSONObject wrapper = items.optJSONObject(i);
                    if (wrapper == null) continue;
                    JSONObject tr = wrapper.optJSONObject("item");
                    if (tr == null) tr = wrapper.optJSONObject("track");
                    Models.Track parsed = Models.Track.fromSpotifyApi(tr);
                    if (parsed != null) {
                        tracks.add(parsed);
                        if (tracks.size() >= maxItems) break;
                    }
                }
            }
            next = page.isNull("next") ? null : page.optString("next", null);
        }
        return tracks;
    }

    // ── Search, Discovery, Deep Cuts, Release Radar, Setlist Resolver ────────

    /** Paginated catalog search (Spotify caps /v1/search at 10 per page). */
    public List<Models.Track> searchTracks(String query, int limit) throws Exception {
        String q = query == null ? "" : query.trim();
        if (q.isEmpty()) return Collections.emptyList();
        int target = Math.max(1, Math.min(200, limit));
        List<Models.Track> tracks = new ArrayList<>();
        int offset = 0;

        while (tracks.size() < target) {
            int pageSize = Math.min(10, target - tracks.size());
            String url = "https://api.spotify.com/v1/search?type=track&q=" + enc(q)
                + "&limit=" + pageSize + "&offset=" + offset;
            JSONObject page = apiGet(url);
            JSONObject tracksObj = page.optJSONObject("tracks");
            JSONArray items = tracksObj != null ? tracksObj.optJSONArray("items") : null;
            if (items == null || items.length() == 0) break;
            for (int i = 0; i < items.length(); i++) {
                Models.Track parsed = Models.Track.fromSpotifyApi(items.optJSONObject(i));
                if (parsed != null) tracks.add(parsed);
            }
            offset += items.length();
            if (items.length() < pageSize) break;
        }
        return tracks.size() > target ? new ArrayList<>(tracks.subList(0, target)) : tracks;
    }

    public List<String> searchArtistIds(String query, int limit) throws Exception {
        String q = query == null ? "" : query.trim();
        if (q.isEmpty()) return Collections.emptyList();
        int cap = Math.max(1, Math.min(10, limit));
        String url = "https://api.spotify.com/v1/search?type=artist&q=" + enc(q) + "&limit=" + cap;
        JSONObject page = apiGet(url);
        JSONObject artistsObj = page.optJSONObject("artists");
        JSONArray items = artistsObj != null ? artistsObj.optJSONArray("items") : null;
        List<String> ids = new ArrayList<>();
        if (items != null) {
            for (int i = 0; i < items.length(); i++) {
                JSONObject obj = items.optJSONObject(i);
                if (obj != null) {
                    String id = obj.optString("id", "").trim();
                    if (!id.isEmpty()) ids.add(id);
                }
            }
        }
        return ids;
    }

    /** Predictive artist name search for live autocomplete (capped at Spotify's 10/page limit). */
    public List<String> searchArtistNames(String query, int limit) throws Exception {
        String q = query == null ? "" : query.trim();
        if (q.isEmpty()) return Collections.emptyList();
        int cap = Math.max(1, Math.min(10, limit));
        String url = "https://api.spotify.com/v1/search?type=artist&q=" + enc(q) + "&limit=" + cap;
        JSONObject page = apiGet(url);
        JSONObject artistsObj = page.optJSONObject("artists");
        JSONArray items = artistsObj != null ? artistsObj.optJSONArray("items") : null;
        List<String> names = new ArrayList<>();
        Set<String> seen = new LinkedHashSet<>();
        if (items != null) {
            for (int i = 0; i < items.length(); i++) {
                JSONObject obj = items.optJSONObject(i);
                if (obj != null) {
                    String name = obj.optString("name", "").trim();
                    String key = name.toLowerCase();
                    if (!name.isEmpty() && seen.add(key)) names.add(name);
                }
            }
        }
        return names;
    }

    public List<JSONObject> getArtistAlbums(String artistId, int limit) throws Exception {
        int cap = Math.max(1, Math.min(10, limit));
        String url = "https://api.spotify.com/v1/artists/" + enc(artistId)
            + "/albums?limit=" + cap + "&include_groups=album,single";
        JSONObject page = apiGet(url);
        JSONArray items = page.optJSONArray("items");
        List<JSONObject> out = new ArrayList<>();
        if (items != null) {
            for (int i = 0; i < items.length(); i++) {
                JSONObject obj = items.optJSONObject(i);
                if (obj != null) out.add(obj);
            }
        }
        return out;
    }

    public List<Models.Track> getAlbumTracks(String albumId, String albumName) throws Exception {
        String url = "https://api.spotify.com/v1/albums/" + enc(albumId) + "/tracks?limit=50";
        JSONObject page = apiGet(url);
        JSONArray items = page.optJSONArray("items");
        List<Models.Track> out = new ArrayList<>();
        if (items != null) {
            for (int i = 0; i < items.length(); i++) {
                Models.Track parsed = Models.Track.fromSpotifyApi(items.optJSONObject(i), albumName);
                if (parsed != null) out.add(parsed);
            }
        }
        return out;
    }

    public Models.ProposalBundle discoverTracks(
        List<String> seeds,
        List<Models.Track> excludedTracks,
        List<Models.Playlist> knownLibrary,
        Set<String> dismissedIds,
        PlaylistEngine.BlacklistStore blacklist,
        Models.FilterConfig config,
        StatusCallback cb
    ) throws Exception {
        List<String> queries = new ArrayList<>();
        if (seeds != null) {
            for (String s : seeds) {
                if (s != null && !s.trim().isEmpty()) queries.add(s.trim());
            }
        }
        boolean randomMode = queries.isEmpty();
        Random rng = new Random();
        if (randomMode) {
            if (cb != null) cb.onStatus("Modo random: eligiendo artistas y moods al azar…");
            Set<String> artistPool = new LinkedHashSet<>();
            if (knownLibrary != null) {
                for (Models.Playlist pl : knownLibrary) {
                    for (Models.Track t : pl.tracks) {
                        for (String a : t.artists) {
                            if (a != null && !a.trim().isEmpty()) artistPool.add(a.trim());
                        }
                    }
                }
            }
            List<String> knownArtists = new ArrayList<>(artistPool);
            Collections.shuffle(knownArtists, rng);
            int pickArtists = Math.min(4, knownArtists.size());
            for (int i = 0; i < pickArtists; i++) queries.add(knownArtists.get(i));

            List<String> moods = new ArrayList<>(Arrays.asList(PlaylistEngine.RANDOM_FALLBACK_QUERIES));
            Collections.shuffle(moods, rng);
            for (int i = 0; i < Math.min(3, moods.size()); i++) queries.add(moods.get(i));
        }

        List<Models.Track> candidates = new ArrayList<>();
        int perQuery = Math.max(20, Math.min(60, config.targetCount));
        for (int i = 0; i < queries.size(); i++) {
            String q = queries.get(i);
            if (cb != null) cb.onStatus("Buscando (" + (i + 1) + "/" + queries.size() + "): " + q + "…");
            candidates.addAll(searchTracks(q, perQuery));
        }

        if (randomMode) Collections.shuffle(candidates, rng);
        if (cb != null) cb.onStatus("Deduplicando y aplicando filtros…");
        return PlaylistEngine.curateWithReserve(candidates, excludedTracks, dismissedIds, blacklist, config);
    }

    public Models.ProposalBundle discoverDeepCuts(
        List<String> artistNames,
        List<Models.Track> excludedTracks,
        Set<String> dismissedIds,
        PlaylistEngine.BlacklistStore blacklist,
        Models.FilterConfig config,
        StatusCallback cb
    ) throws Exception {
        List<Models.Track> raw = new ArrayList<>();
        for (String artist : artistNames) {
            if (cb != null) cb.onStatus("Explorando discografía de " + artist + "…");
            List<String> ids = searchArtistIds(artist, 1);
            if (ids.isEmpty()) continue;
            List<JSONObject> albums = getArtistAlbums(ids.get(0), 6);
            for (JSONObject alb : albums) {
                String albId = alb.optString("id", "").trim();
                String albName = alb.optString("name", "").trim();
                if (!albId.isEmpty()) {
                    raw.addAll(getAlbumTracks(albId, albName));
                }
            }
        }
        if (cb != null) cb.onStatus("Filtrando y deduplicando Deep Cuts…");
        return PlaylistEngine.curateWithReserve(raw, excludedTracks, dismissedIds, blacklist, config);
    }

    public Models.ProposalBundle findNewReleases(
        List<String> artistNames,
        int days,
        List<Models.Track> excludedTracks,
        Set<String> dismissedIds,
        PlaylistEngine.BlacklistStore blacklist,
        Models.FilterConfig config,
        StatusCallback cb
    ) throws Exception {
        LocalDate cutoff = LocalDate.now().minusDays(Math.max(1, days));
        List<Models.Track> raw = new ArrayList<>();
        for (String artist : artistNames) {
            if (cb != null) cb.onStatus("Buscando estrenos de " + artist + "…");
            List<String> ids = searchArtistIds(artist, 1);
            if (ids.isEmpty()) continue;
            List<JSONObject> albums = getArtistAlbums(ids.get(0), 10);
            for (JSONObject alb : albums) {
                LocalDate rel = parseSpotifyDate(alb.optString("release_date", ""));
                if (rel == null || rel.isBefore(cutoff)) continue;
                String albId = alb.optString("id", "").trim();
                String albName = alb.optString("name", "").trim();
                if (!albId.isEmpty()) {
                    raw.addAll(getAlbumTracks(albId, albName));
                }
            }
        }
        if (cb != null) cb.onStatus("Deduplicando lanzamientos…");
        return PlaylistEngine.curateWithReserve(raw, excludedTracks, dismissedIds, blacklist, config);
    }

    private static LocalDate parseSpotifyDate(String raw) {
        if (raw == null || raw.trim().isEmpty()) return null;
        String[] parts = raw.trim().split("-");
        try {
            int year = Integer.parseInt(parts[0]);
            int month = parts.length >= 2 ? Integer.parseInt(parts[1]) : 1;
            int day = parts.length >= 3 ? Integer.parseInt(parts[2]) : 1;
            return LocalDate.of(year, month, day);
        } catch (Exception e) {
            return null;
        }
    }

    public Models.ResolveResult resolveFreeform(String rawText, StatusCallback cb) throws Exception {
        List<String> queries = PlaylistEngine.parseFreeformLines(rawText);
        List<Models.Track> matched = new ArrayList<>();
        List<String> unmatched = new ArrayList<>();
        for (int i = 0; i < queries.size(); i++) {
            String q = queries.get(i);
            if (cb != null) cb.onStatus("Resolviendo " + (i + 1) + "/" + queries.size() + ": " + q + "…");
            List<Models.Track> hits = searchTracks(q, 1);
            if (!hits.isEmpty()) matched.add(hits.get(0));
            else unmatched.add(q);
        }
        List<Models.Track> unique = PlaylistEngine.deduplicate(matched, null);
        return new Models.ResolveResult(unique, unmatched);
    }

    // ── Export: Create / Append / Sync (Diff) + Dry-Run ──────────────────────

    public Models.ExportReport exportTracks(
        List<Models.Track> tracks,
        String mode,
        String playlistName,
        String targetPlaylistId,
        String targetPlaylistName,
        boolean dryRun,
        StatusCallback cb
    ) throws Exception {
        if (tracks == null || tracks.isEmpty()) {
            throw new IllegalStateException("No hay canciones en Mi Lista para guardar.");
        }

        if ("sync".equals(mode)) {
            if (targetPlaylistId == null || targetPlaylistId.isEmpty() || "__liked__".equals(targetPlaylistId)) {
                throw new IllegalStateException("Selecciona una playlist destino válida para sincronizar.");
            }
            if (cb != null) cb.onStatus("Calculando diferencias (Diff)…");
            List<Models.Track> existing = fetchPlaylistTracks(targetPlaylistId, 1000);
            Models.PlaylistDiff diff = PlaylistEngine.computeDiff(tracks, existing);
            String label = targetPlaylistName != null && !targetPlaylistName.isEmpty() ? targetPlaylistName : targetPlaylistId;
            if (dryRun) {
                return new Models.ExportReport(label, mode, diff.toAdd.size(), diff.unchanged.size(), diff.toRemove.size(), true);
            }
            if (!diff.toRemove.isEmpty()) {
                if (cb != null) cb.onStatus("Quitando " + diff.toRemove.size() + " canciones sobrantes…");
                removeTracksFromPlaylist(targetPlaylistId, toUris(diff.toRemove));
            }
            if (!diff.toAdd.isEmpty()) {
                if (cb != null) cb.onStatus("Agregando " + diff.toAdd.size() + " canciones nuevas…");
                addTracksToPlaylist(targetPlaylistId, toUris(diff.toAdd));
            }
            return new Models.ExportReport(label, mode, diff.toAdd.size(), diff.unchanged.size(), diff.toRemove.size(), false);
        }

        if ("append".equals(mode)) {
            if (targetPlaylistId == null || targetPlaylistId.isEmpty() || "__liked__".equals(targetPlaylistId)) {
                throw new IllegalStateException("Selecciona una playlist destino válida para anexar.");
            }
            if (cb != null) cb.onStatus("Verificando duplicados en destino…");
            List<Models.Track> existing = fetchPlaylistTracks(targetPlaylistId, 1000);
            int[] skippedOut = new int[1];
            List<Models.Track> toAdd = PlaylistEngine.subtract(tracks, existing, null, skippedOut);
            String label = targetPlaylistName != null && !targetPlaylistName.isEmpty() ? targetPlaylistName : targetPlaylistId;
            if (dryRun) {
                return new Models.ExportReport(label, mode, toAdd.size(), skippedOut[0], 0, true);
            }
            if (!toAdd.isEmpty()) {
                if (cb != null) cb.onStatus("Agregando " + toAdd.size() + " canciones…");
                addTracksToPlaylist(targetPlaylistId, toUris(toAdd));
            }
            return new Models.ExportReport(label, mode, toAdd.size(), skippedOut[0], 0, false);
        }

        // Default: create new playlist
        String cleanName = (playlistName == null || playlistName.trim().isEmpty()) ? "Ode Playlist" : playlistName.trim();
        if (dryRun) {
            return new Models.ExportReport(cleanName, "create", tracks.size(), 0, 0, true);
        }
        if (cb != null) cb.onStatus("Creando playlist \"" + cleanName + "\"…");
        String createdName = createPlaylistWithTracks(cleanName, toUris(tracks));
        return new Models.ExportReport(createdName, "create", tracks.size(), 0, 0, false);
    }

    private static List<String> toUris(List<Models.Track> tracks) {
        List<String> uris = new ArrayList<>(tracks.size());
        for (Models.Track t : tracks) {
            if (t.uri != null && !t.uri.trim().isEmpty()) uris.add(t.uri.trim());
        }
        return uris;
    }

    public String createPlaylistWithTracks(String name, List<String> uris) throws Exception {
        JSONObject createBody = new JSONObject();
        createBody.put("name", name);
        createBody.put("description", "Creada con Ode Playlists");
        createBody.put("public", false);

        JSONObject created = apiPostJson("https://api.spotify.com/v1/me/playlists", createBody);
        String playlistId = created.optString("id", "").trim();
        if (playlistId.isEmpty()) {
            throw new IllegalStateException("Spotify no devolvió el ID de la playlist creada.");
        }
        addTracksToPlaylist(playlistId, uris);
        return created.optString("name", name);
    }

    public void addTracksToPlaylist(String playlistId, List<String> uris) throws Exception {
        List<String> cleanUris = new ArrayList<>();
        for (String u : uris) {
            if (u != null && !u.trim().isEmpty()) cleanUris.add(u.trim());
        }
        for (int i = 0; i < cleanUris.size(); i += 100) {
            int end = Math.min(i + 100, cleanUris.size());
            JSONArray arr = new JSONArray();
            for (int j = i; j < end; j++) arr.put(cleanUris.get(j));
            JSONObject addBody = new JSONObject();
            addBody.put("uris", arr);
            apiPostJson("https://api.spotify.com/v1/playlists/" + enc(playlistId) + "/items", addBody);
        }
    }

    public void removeTracksFromPlaylist(String playlistId, List<String> uris) throws Exception {
        List<String> cleanUris = new ArrayList<>();
        for (String u : uris) {
            if (u != null && !u.trim().isEmpty()) cleanUris.add(u.trim());
        }
        for (int i = 0; i < cleanUris.size(); i += 100) {
            int end = Math.min(i + 100, cleanUris.size());
            JSONArray arr = new JSONArray();
            for (int j = i; j < end; j++) {
                JSONObject obj = new JSONObject();
                obj.put("uri", cleanUris.get(j));
                arr.put(obj);
            }
            JSONObject delBody = new JSONObject();
            delBody.put("tracks", arr);
            apiDeleteJson("https://api.spotify.com/v1/playlists/" + enc(playlistId) + "/items", delBody);
        }
    }

    // ── Local Cache ──────────────────────────────────────────────────────────

    public void saveCache(List<Models.Playlist> playlists) {
        try {
            JSONArray arr = new JSONArray();
            for (Models.Playlist pl : playlists) arr.put(pl.toJson());
            JSONObject root = new JSONObject();
            root.put("playlists", arr);
            File file = new File(context.getFilesDir(), CACHE_FILE);
            File tmp = new File(context.getFilesDir(), CACHE_FILE + ".tmp");
            try (FileOutputStream fos = new FileOutputStream(tmp)) {
                fos.write(root.toString().getBytes(StandardCharsets.UTF_8));
                fos.flush();
            }
            if (!tmp.renameTo(file)) {
                try (FileOutputStream fos = new FileOutputStream(file)) {
                    fos.write(root.toString().getBytes(StandardCharsets.UTF_8));
                }
                tmp.delete();
            }
        } catch (Exception ignored) {
        }
    }

    public List<Models.Playlist> loadCache() {
        List<Models.Playlist> out = new ArrayList<>();
        File file = new File(context.getFilesDir(), CACHE_FILE);
        if (!file.exists()) return out;
        try (FileInputStream fis = new FileInputStream(file)) {
            byte[] data = readAllBytesCompat(fis);
            JSONObject root = new JSONObject(new String(data, StandardCharsets.UTF_8));
            JSONArray arr = root.optJSONArray("playlists");
            if (arr != null) {
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject obj = arr.optJSONObject(i);
                    if (obj != null) out.add(Models.Playlist.fromJson(obj));
                }
            }
        } catch (Throwable ignored) {
        }
        return out;
    }

    // ── HTTP Plumbing ────────────────────────────────────────────────────────

    private JSONObject apiGet(String urlStr) throws Exception {
        return apiRequest("GET", urlStr, null);
    }

    private JSONObject apiPostJson(String urlStr, JSONObject payload) throws Exception {
        return apiRequest("POST", urlStr, payload);
    }

    private JSONObject apiDeleteJson(String urlStr, JSONObject payload) throws Exception {
        return apiRequest("DELETE", urlStr, payload);
    }

    private JSONObject apiRequest(String method, String urlStr, JSONObject payload) throws Exception {
        boolean retriedAuth = false;
        int rateRetries = 0;
        while (true) {
            String token = ensureAccessToken(retriedAuth);
            HttpURLConnection conn = (HttpURLConnection) new URL(urlStr).openConnection();
            conn.setRequestMethod(method);
            conn.setRequestProperty("Authorization", "Bearer " + token);
            conn.setRequestProperty("Accept", "application/json");
            conn.setConnectTimeout(15000);
            conn.setReadTimeout(20000);
            if (payload != null) {
                conn.setDoOutput(true);
                conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                try (OutputStream os = conn.getOutputStream()) {
                    os.write(payload.toString().getBytes(StandardCharsets.UTF_8));
                }
            }
            int code = conn.getResponseCode();
            if (code == 401 && !retriedAuth) {
                conn.disconnect();
                retriedAuth = true;
                continue;
            }
            if (code == 429 && rateRetries < 2) {
                int waitSec = Math.min(10, Math.max(1, conn.getHeaderFieldInt("Retry-After", 2)));
                conn.disconnect();
                rateRetries++;
                Thread.sleep(waitSec * 1000L);
                continue;
            }
            String body = readStream(code >= 200 && code < 300 ? conn.getInputStream() : conn.getErrorStream());
            conn.disconnect();
            if (code == 429) {
                throw new HttpException(429, "Spotify limitó temporalmente las peticiones. Espera unos segundos.");
            }
            if (code < 200 || code >= 300) {
                throw new HttpException(code, extractErrorMessage(body));
            }
            String trimmed = body.trim();
            return trimmed.isEmpty() ? new JSONObject() : new JSONObject(trimmed);
        }
    }

    private static JSONObject postForm(String urlStr, String formBody) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(urlStr).openConnection();
        conn.setRequestMethod("POST");
        conn.setDoOutput(true);
        conn.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
        conn.setRequestProperty("Accept", "application/json");
        conn.setConnectTimeout(15000);
        conn.setReadTimeout(20000);
        try (OutputStream os = conn.getOutputStream()) {
            os.write(formBody.getBytes(StandardCharsets.UTF_8));
        }
        int code = conn.getResponseCode();
        String body = readStream(code >= 200 && code < 300 ? conn.getInputStream() : conn.getErrorStream());
        conn.disconnect();
        if (code < 200 || code >= 300) {
            throw new HttpException(code, extractErrorMessage(body));
        }
        return new JSONObject(body);
    }

    private static String extractErrorMessage(String body) {
        if (body == null || body.trim().isEmpty()) return "Error desconocido de Spotify";
        try {
            JSONObject obj = new JSONObject(body);
            JSONObject err = obj.optJSONObject("error");
            if (err != null) {
                String msg = err.optString("message", "").trim();
                if (!msg.isEmpty()) return msg;
            }
            String desc = obj.optString("error_description", "").trim();
            if (!desc.isEmpty()) return desc;
            String errStr = obj.optString("error", "").trim();
            if (!errStr.isEmpty()) return errStr;
        } catch (Exception ignored) {
        }
        String trimmed = body.trim();
        return trimmed.length() > 180 ? trimmed.substring(0, 180) + "…" : trimmed;
    }

    private static byte[] readAllBytesCompat(InputStream is) throws IOException {
        if (is == null) return new byte[0];
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = is.read(buf)) != -1) {
            baos.write(buf, 0, n);
        }
        return baos.toByteArray();
    }

    private static String readStream(InputStream is) throws IOException {
        if (is == null) return "";
        try (InputStream in = is) {
            return new String(readAllBytesCompat(in), StandardCharsets.UTF_8);
        }
    }

    private static String enc(String s) throws Exception {
        return URLEncoder.encode(s, "UTF-8");
    }
}
