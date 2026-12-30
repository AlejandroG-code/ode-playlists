package com.ode.playlists;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.util.TypedValue;
import android.view.View;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * Clean minimal vertical bar chart showing real track counts of the user's top playlists,
 * inspired by the monochrome Stats bar chart aesthetic and dynamically themed.
 */
public final class PlaylistBarChartView extends View {
    private final Paint barPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint peakPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint labelPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF rect = new RectF();

    private List<String> labels = Collections.emptyList();
    private List<Integer> values = Collections.emptyList();

    public PlaylistBarChartView(Context context) {
        super(context);
        labelPaint.setTextAlign(Paint.Align.CENTER);
        labelPaint.setTextSize(TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_SP, 9.5f, getResources().getDisplayMetrics()));
    }

    public void setTheme(UiThemes.Theme theme) {
        barPaint.setColor(theme.border);
        peakPaint.setColor(theme.accent);
        labelPaint.setColor(theme.muted);
        invalidate();
    }

    public void setPlaylists(List<Models.Playlist> playlists) {
        List<Models.Playlist> sorted = new ArrayList<>();
        if (playlists != null) {
            for (Models.Playlist pl : playlists) {
                if (!pl.tracks.isEmpty()) sorted.add(pl);
            }
        }
        sorted.sort((a, b) -> Integer.compare(b.tracks.size(), a.tracks.size()));
        int cap = Math.min(7, sorted.size());
        List<String> nextL = new ArrayList<>(cap);
        List<Integer> nextV = new ArrayList<>(cap);
        for (int i = 0; i < cap; i++) {
            Models.Playlist pl = sorted.get(i);
            String n = pl.name.trim();
            if (n.length() > 6) n = n.substring(0, 6);
            nextL.add(n);
            nextV.add(pl.tracks.size());
        }
        this.labels = nextL;
        this.values = nextV;
        invalidate();
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        int n = values.size();
        if (n == 0) return;

        float w = getWidth();
        float h = getHeight();
        float dp = getResources().getDisplayMetrics().density;
        float topPad = 8f * dp;
        float labelH = 18f * dp;
        float chartH = Math.max(12f * dp, h - topPad - labelH);

        int maxVal = 1;
        int peakIdx = 0;
        for (int i = 0; i < n; i++) {
            if (values.get(i) > maxVal) {
                maxVal = values.get(i);
                peakIdx = i;
            }
        }

        float slotW = w / n;
        float barW = Math.min(26f * dp, slotW * 0.52f);
        float radius = 5f * dp;

        for (int i = 0; i < n; i++) {
            float ratio = Math.max(0.14f, values.get(i) / (float) maxVal);
            float barH = chartH * ratio;
            float cx = slotW * i + slotW * 0.5f;
            float left = cx - barW * 0.5f;
            float top = topPad + (chartH - barH);
            float right = cx + barW * 0.5f;
            float bottom = topPad + chartH;

            rect.set(left, top, right, bottom);
            canvas.drawRoundRect(rect, radius, radius, i == peakIdx ? peakPaint : barPaint);
            canvas.drawText(labels.get(i), cx, h - 3f * dp, labelPaint);
        }
    }
}
