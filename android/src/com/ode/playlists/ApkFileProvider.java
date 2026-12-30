package com.ode.playlists;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;

/**
 * Minimal read-only ContentProvider that exposes only the downloaded update APK
 * inside the app's cache directory to the Android package installer.
 */
public final class ApkFileProvider extends ContentProvider {
    public static final String AUTHORITY = "com.ode.playlists.apkprovider";
    public static final String APK_FILENAME = "update.apk";

    public static Uri getUpdateApkUri() {
        return new Uri.Builder()
            .scheme("content")
            .authority(AUTHORITY)
            .appendPath(APK_FILENAME)
            .build();
    }

    public static File getUpdateApkFile(Context context) {
        return new File(context.getApplicationContext().getCacheDir(), APK_FILENAME);
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    private File resolveSafeFile(Uri uri) throws FileNotFoundException {
        if (uri == null || !("/" + APK_FILENAME).equals(uri.getPath())) {
            throw new FileNotFoundException("Archivo no permitido");
        }
        Context ctx = getContext();
        if (ctx == null) throw new FileNotFoundException("Contexto no disponible");
        File f = getUpdateApkFile(ctx);
        if (!f.exists() || !f.isFile()) {
            throw new FileNotFoundException("APK de actualización no encontrado");
        }
        return f;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        File f = resolveSafeFile(uri);
        return ParcelFileDescriptor.open(f, ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public String getType(Uri uri) {
        return "application/vnd.android.package-archive";
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection, String[] selectionArgs, String sortOrder) {
        try {
            File f = resolveSafeFile(uri);
            String[] cols = (projection != null && projection.length > 0)
                ? projection
                : new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
            MatrixCursor cursor = new MatrixCursor(cols, 1);
            Object[] row = new Object[cols.length];
            for (int i = 0; i < cols.length; i++) {
                if (OpenableColumns.DISPLAY_NAME.equals(cols[i])) {
                    row[i] = "OdePlaylists-update.apk";
                } else if (OpenableColumns.SIZE.equals(cols[i])) {
                    row[i] = f.length();
                } else {
                    row[i] = null;
                }
            }
            cursor.addRow(row);
            return cursor;
        } catch (Exception e) {
            return null;
        }
    }

    @Override public Uri insert(Uri uri, ContentValues values) { return null; }
    @Override public int delete(Uri uri, String selection, String[] selectionArgs) { return 0; }
    @Override public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) { return 0; }
}
