package com.ode.playlists;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Self-updater for Ode Playlists:
 * checks GitHub (version.json or GitHub Releases), posts Android notifications,
 * downloads the signed APK in-app, and launches Android's native updater.
 */
public final class AppUpdater {
    public static final String EXTRA_OPEN_UPDATE = "open_update_dialog";
    public static final String DEFAULT_UPDATE_SOURCE = "AlejandroG-code/ode-playlists";
    public static final String CHANNEL_ID = "ode_updates";
    private static final int NOTIFICATION_ID = 4201;
    private static final int JOB_ID = 4202;
    private static final String PREFS = "ode_updater_prefs";
    private static final long CHECK_INTERVAL_MS = 6L * 60L * 60L * 1000L; // 6 hours
    private static final long LAUNCH_THROTTLE_MS = 30L * 60L * 1000L;    // 30 minutes

    public interface DownloadProgress {
        void onProgress(int percent, long downloadedBytes, long totalBytes);
    }

    public static final class ReleaseInfo {
        public final int versionCode;
        public final String versionName;
        public final String apkUrl;
        public final String notes;
        public final boolean updateAvailable;

        public ReleaseInfo(int versionCode, String versionName, String apkUrl, String notes, boolean updateAvailable) {
            this.versionCode = versionCode;
            this.versionName = versionName == null ? "" : versionName.trim();
            this.apkUrl = apkUrl == null ? "" : apkUrl.trim();
            this.notes = notes == null ? "" : notes.trim();
            this.updateAvailable = updateAvailable;
        }
    }

    private final Context context;
    private final SharedPreferences prefs;

    public AppUpdater(Context context) {
        this.context = context.getApplicationContext();
        this.prefs = this.context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    public String getUpdateSource() {
        return DEFAULT_UPDATE_SOURCE;
    }

    public void setUpdateSource(String source) {
        // Repo is preconfigured automatically (AlejandroG-code/ode-playlists).
        scheduleBackgroundChecks(context);
    }

    public static String normalizeSource(String raw) {
        if (raw == null) return "";
        String s = raw.trim();
        if (s.isEmpty()) return "";
        if (s.startsWith("https://github.com/")) {
            s = s.substring("https://github.com/".length());
            if (s.endsWith(".git")) s = s.substring(0, s.length() - 4);
            while (s.endsWith("/")) s = s.substring(0, s.length() - 1);
            String[] parts = s.split("/");
            if (parts.length >= 2) return parts[0] + "/" + parts[1];
        }
        return s;
    }

    public int getInstalledVersionCode() {
        try {
            PackageInfo pi = context.getPackageManager().getPackageInfo(context.getPackageName(), 0);
            if (Build.VERSION.SDK_INT >= 28) {
                return (int) pi.getLongVersionCode();
            }
            @SuppressWarnings("deprecation")
            int code = pi.versionCode;
            return code;
        } catch (Exception e) {
            return 1;
        }
    }

    public String getInstalledVersionName() {
        try {
            PackageInfo pi = context.getPackageManager().getPackageInfo(context.getPackageName(), 0);
            return pi.versionName == null ? "1.0.0" : pi.versionName;
        } catch (Exception e) {
            return "1.0.0";
        }
    }

    public boolean shouldAutoCheckOnLaunch() {
        if (getUpdateSource().isEmpty()) return false;
        long last = prefs.getLong("last_check_ms", 0L);
        return (System.currentTimeMillis() - last) >= LAUNCH_THROTTLE_MS;
    }

    public ReleaseInfo checkForUpdate() throws Exception {
        String source = getUpdateSource();
        if (source.isEmpty()) {
            throw new IllegalStateException("Configura primero tu repositorio de GitHub (ej: AlejandroG-code/ode-playlists).");
        }
        prefs.edit().putLong("last_check_ms", System.currentTimeMillis()).apply();

        ReleaseInfo info;
        if (source.startsWith("https://") || source.startsWith("http://")) {
            info = fetchManifestUrl(source, null, null);
        } else if (source.contains("/")) {
            info = fetchFromGithubRepo(source);
        } else {
            throw new IllegalStateException("Formato inválido. Usa usuario/repo (ej: AlejandroG-code/ode-playlists) o una URL https://…/version.json");
        }
        return info;
    }

    private ReleaseInfo fetchFromGithubRepo(String ownerRepo) throws Exception {
        // Resolve exact latest commit SHA so raw.githubusercontent.com NEVER serves a 5-min stale CDN cache.
        String ref = resolveLatestCommitSha(ownerRepo);
        String branchRef = (ref != null && !ref.isEmpty()) ? ref : "main";

        // 1. Try version.json at exact commit SHA (or main/master fallback)
        String[] rawCandidates = {
            "https://raw.githubusercontent.com/" + ownerRepo + "/" + branchRef + "/android/version.json",
            "https://raw.githubusercontent.com/" + ownerRepo + "/" + branchRef + "/version.json",
            "https://raw.githubusercontent.com/" + ownerRepo + "/main/android/version.json",
            "https://raw.githubusercontent.com/" + ownerRepo + "/master/android/version.json"
        };
        for (String url : rawCandidates) {
            try {
                return fetchManifestUrl(url, ownerRepo, ref);
            } catch (HttpNotFound ignored) {
            }
        }

        // 2. Fall back to GitHub Releases API (/releases/latest)
        String apiUrl = "https://api.github.com/repos/" + ownerRepo + "/releases/latest";
        String body = httpGetString(apiUrl);
        JSONObject rel = new JSONObject(body);
        String tag = rel.optString("tag_name", "").trim();
        String verName = stripLeadingV(tag);
        String notes = rel.optString("body", "").trim();
        String apkUrl = "";
        JSONArray assets = rel.optJSONArray("assets");
        if (assets != null) {
            for (int i = 0; i < assets.length(); i++) {
                JSONObject a = assets.optJSONObject(i);
                if (a == null) continue;
                String name = a.optString("name", "").toLowerCase();
                if (name.endsWith(".apk")) {
                    apkUrl = a.optString("browser_download_url", "").trim();
                    break;
                }
            }
        }
        if (apkUrl.isEmpty()) {
            throw new IllegalStateException("El último Release (" + tag + ") no tiene un archivo .apk adjunto.");
        }
        boolean newer = isNewerVersion(0, verName, getInstalledVersionCode(), getInstalledVersionName());
        return new ReleaseInfo(0, verName, apkUrl, notes, newer);
    }

    private String resolveLatestCommitSha(String ownerRepo) {
        try {
            String body = httpGetString("https://api.github.com/repos/" + ownerRepo + "/commits/main");
            String sha = new JSONObject(body).optString("sha", "").trim();
            return sha.length() >= 7 ? sha : null;
        } catch (Exception ignored) {
            return null;
        }
    }

    private ReleaseInfo fetchManifestUrl(String url, String ownerRepo, String commitSha) throws Exception {
        String body = httpGetString(url);
        JSONObject obj = new JSONObject(body);
        int code = obj.optInt("versionCode", 0);
        String name = stripLeadingV(obj.optString("versionName", obj.optString("version", "")));
        String apkUrl = obj.optString("apkUrl", "").trim();
        if (apkUrl.isEmpty() && ownerRepo != null) {
            String ref = (commitSha != null && !commitSha.isEmpty()) ? commitSha : "main";
            apkUrl = "https://raw.githubusercontent.com/" + ownerRepo + "/" + ref + "/dist/OdePlaylists.apk";
        } else if (ownerRepo != null && commitSha != null && !commitSha.isEmpty()) {
            // Pin APK download URL to exact commit SHA to bypass Fastly's 5-minute /main/ CDN cache
            String mainPrefix = "https://raw.githubusercontent.com/" + ownerRepo + "/main/";
            if (apkUrl.startsWith(mainPrefix)) {
                apkUrl = "https://raw.githubusercontent.com/" + ownerRepo + "/" + commitSha + "/"
                    + apkUrl.substring(mainPrefix.length());
            }
        }
        String notes = obj.optString("notes", "").trim();
        if (apkUrl.isEmpty()) {
            throw new IllegalStateException("version.json no especifica 'apkUrl'.");
        }
        boolean newer = isNewerVersion(code, name, getInstalledVersionCode(), getInstalledVersionName());
        return new ReleaseInfo(code, name, apkUrl, notes, newer);
    }

    public static boolean isNewerVersion(int remoteCode, String remoteName, int localCode, String localName) {
        if (remoteCode > 0 && localCode > 0) {
            if (remoteCode > localCode) return true;
            if (remoteCode < localCode) return false;
        }
        return compareSemver(remoteName, localName) > 0;
    }

    public static int compareSemver(String a, String b) {
        int[] pa = parseVersionParts(a);
        int[] pb = parseVersionParts(b);
        int len = Math.max(pa.length, pb.length);
        for (int i = 0; i < len; i++) {
            int va = i < pa.length ? pa[i] : 0;
            int vb = i < pb.length ? pb[i] : 0;
            if (va != vb) return Integer.compare(va, vb);
        }
        return 0;
    }

    private static int[] parseVersionParts(String raw) {
        String clean = stripLeadingV(raw);
        if (clean.isEmpty()) return new int[]{0};
        String[] parts = clean.split("[^0-9]+");
        int[] nums = new int[parts.length];
        for (int i = 0; i < parts.length; i++) {
            try {
                nums[i] = parts[i].isEmpty() ? 0 : Integer.parseInt(parts[i]);
            } catch (Exception e) {
                nums[i] = 0;
            }
        }
        return nums;
    }

    private static String stripLeadingV(String s) {
        if (s == null) return "";
        String t = s.trim();
        if (t.startsWith("v") || t.startsWith("V")) t = t.substring(1).trim();
        return t;
    }

    public File downloadApk(String apkUrl, DownloadProgress progress) throws Exception {
        if (apkUrl == null || !apkUrl.startsWith("https://")) {
            throw new IllegalStateException("La URL de descarga debe usar HTTPS.");
        }
        File target = ApkFileProvider.getUpdateApkFile(context);
        File tmp = new File(target.getParentFile(), "update.apk.tmp");

        HttpURLConnection conn = openFollowingRedirects(apkUrl, 5);
        try {
            int code = conn.getResponseCode();
            if (code < 200 || code >= 300) {
                throw new IOException("Error descargando APK (HTTP " + code + ")");
            }
            long total = conn.getContentLengthLong();
            long downloaded = 0;
            int lastPct = -1;
            try (InputStream in = conn.getInputStream(); FileOutputStream fos = new FileOutputStream(tmp)) {
                byte[] buf = new byte[16384];
                int n;
                while ((n = in.read(buf)) != -1) {
                    fos.write(buf, 0, n);
                    downloaded += n;
                    if (progress != null && total > 0) {
                        int pct = (int) Math.min(100, (downloaded * 100L) / total);
                        if (pct != lastPct) {
                            lastPct = pct;
                            progress.onProgress(pct, downloaded, total);
                        }
                    }
                }
                fos.flush();
            }
        } finally {
            conn.disconnect();
        }

        // Basic sanity check: APK must be a ZIP archive (PK\x03\x04) and >= 10 KB
        if (!tmp.exists() || tmp.length() < 10_000) {
            tmp.delete();
            throw new IllegalStateException("El archivo descargado está incompleto o no es una APK válida.");
        }
        byte[] magic = new byte[4];
        try (InputStream check = new java.io.FileInputStream(tmp)) {
            if (check.read(magic) < 4 || magic[0] != 0x50 || magic[1] != 0x4B || magic[2] != 0x03 || magic[3] != 0x04) {
                tmp.delete();
                throw new IllegalStateException("La URL devolvió un archivo inválido (no es una APK).");
            }
        }

        if (target.exists()) target.delete();
        if (!tmp.renameTo(target)) {
            throw new IOException("No se pudo preparar la APK descargada.");
        }
        return target;
    }

    public void launchInstaller(Context activityContext) {
        Uri uri = ApkFileProvider.getUpdateApkUri();
        Intent intent = new Intent(Intent.ACTION_VIEW);
        intent.setDataAndType(uri, "application/vnd.android.package-archive");
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
        activityContext.startActivity(intent);
    }

    // ── Android Notification & Background JobScheduler ───────────────────────

    public void maybeNotifyNewVersion(ReleaseInfo info) {
        if (info == null || !info.updateAvailable) return;
        String versionKey = info.versionName + "#" + info.versionCode;
        String lastNotified = prefs.getString("last_notified_version", "");
        if (versionKey.equals(lastNotified)) return;

        NotificationManager nm = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;

        NotificationChannel ch = new NotificationChannel(
            CHANNEL_ID,
            "Actualizaciones de Ode",
            NotificationManager.IMPORTANCE_DEFAULT
        );
        ch.setDescription("Avisa cuando hay una nueva versión disponible en el repositorio.");
        nm.createNotificationChannel(ch);

        Intent openIntent = new Intent(context, MainActivity.class);
        openIntent.putExtra(EXTRA_OPEN_UPDATE, true);
        openIntent.addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
        PendingIntent pi = PendingIntent.getActivity(context, NOTIFICATION_ID, openIntent, flags);

        String verLabel = info.versionName.isEmpty() ? ("v" + info.versionCode) : ("v" + info.versionName);
        String text = info.notes.isEmpty()
            ? "Toca para descargar e instalar " + verLabel + " directamente."
            : info.notes;

        Notification notif = new Notification.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_launcher)
            .setContentTitle("Nueva versión de Ode Playlists (" + verLabel + ")")
            .setContentText(text)
            .setAutoCancel(true)
            .setContentIntent(pi)
            .build();

        try {
            nm.notify(NOTIFICATION_ID, notif);
            prefs.edit().putString("last_notified_version", versionKey).apply();
        } catch (SecurityException ignored) {
            // User declined POST_NOTIFICATIONS on Android 13+; in-app banner still works.
        }
    }

    public static void scheduleBackgroundChecks(Context context) {
        JobScheduler js = (JobScheduler) context.getSystemService(Context.JOB_SCHEDULER_SERVICE);
        if (js == null) return;
        ComponentName cn = new ComponentName(context, UpdateCheckJobService.class);
        JobInfo job = new JobInfo.Builder(JOB_ID, cn)
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
            .setPeriodic(CHECK_INTERVAL_MS)
            .setPersisted(true)
            .build();
        try {
            js.schedule(job);
        } catch (Exception ignored) {
        }
    }

    public static void cancelBackgroundChecks(Context context) {
        JobScheduler js = (JobScheduler) context.getSystemService(Context.JOB_SCHEDULER_SERVICE);
        if (js != null) js.cancel(JOB_ID);
    }

    // ── HTTP Helpers ─────────────────────────────────────────────────────────

    private static final class HttpNotFound extends IOException {}

    private static String httpGetString(String urlStr) throws Exception {
        HttpURLConnection conn = openFollowingRedirects(urlStr, 5);
        try {
            int code = conn.getResponseCode();
            if (code == 404) throw new HttpNotFound();
            InputStream is = (code >= 200 && code < 300) ? conn.getInputStream() : conn.getErrorStream();
            ByteArrayOutputStream baos = new ByteArrayOutputStream();
            if (is != null) {
                try (InputStream in = is) {
                    byte[] buf = new byte[8192];
                    int n;
                    while ((n = in.read(buf)) != -1) baos.write(buf, 0, n);
                }
            }
            String body = new String(baos.toByteArray(), StandardCharsets.UTF_8);
            if (code < 200 || code >= 300) {
                throw new IOException("HTTP " + code + " al consultar actualizaciones");
            }
            return body;
        } finally {
            conn.disconnect();
        }
    }

    private static HttpURLConnection openFollowingRedirects(String urlStr, int maxRedirects) throws IOException {
        String current = urlStr;
        for (int i = 0; i <= maxRedirects; i++) {
            HttpURLConnection conn = (HttpURLConnection) new URL(current).openConnection();
            conn.setInstanceFollowRedirects(false);
            conn.setUseCaches(false);
            conn.setRequestMethod("GET");
            conn.setRequestProperty("User-Agent", "OdePlaylists-Android");
            conn.setRequestProperty("Accept", "application/json, application/vnd.github+json, */*");
            conn.setRequestProperty("Cache-Control", "no-cache");
            conn.setRequestProperty("Pragma", "no-cache");
            conn.setConnectTimeout(15000);
            conn.setReadTimeout(30000);
            int code = conn.getResponseCode();
            if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                String loc = conn.getHeaderField("Location");
                conn.disconnect();
                if (loc == null || loc.trim().isEmpty()) {
                    throw new IOException("Redirección vacía al descargar");
                }
                current = new URL(new URL(current), loc.trim()).toString();
                continue;
            }
            return conn;
        }
        throw new IOException("Demasiadas redirecciones");
    }
}
