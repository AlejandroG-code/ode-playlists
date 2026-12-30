package com.ode.playlists;

import android.app.job.JobParameters;
import android.app.job.JobService;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Periodic background JobService that polls the configured GitHub repository
 * and posts a notification when a newer APK release is available.
 */
public final class UpdateCheckJobService extends JobService {
    private final ExecutorService executor = Executors.newSingleThreadExecutor();

    @Override
    public boolean onStartJob(JobParameters params) {
        executor.execute(() -> {
            try {
                AppUpdater updater = new AppUpdater(getApplicationContext());
                if (!updater.getUpdateSource().isEmpty()) {
                    AppUpdater.ReleaseInfo info = updater.checkForUpdate();
                    if (info != null && info.updateAvailable) {
                        updater.maybeNotifyNewVersion(info);
                    }
                }
            } catch (Exception ignored) {
            } finally {
                jobFinished(params, false);
            }
        });
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        return true;
    }

    @Override
    public void onDestroy() {
        super.onDestroy();
        executor.shutdownNow();
    }
}
