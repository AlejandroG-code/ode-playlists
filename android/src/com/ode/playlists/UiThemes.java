package com.ode.playlists;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;

/**
 * Exact 35 curated Ode UI themes (20 Oscuros, 5 Claros, 10 Pastel suave)
 * synchronized 1-to-1 with desktop (lilt/ui_themes.py).
 */
public final class UiThemes {
    private static final String PREFS = "ode_theme_prefs";
    private static final String KEY_THEME = "ui_theme";
    public static final String DEFAULT_ANDROID_THEME = "Nieve";

    public static final String CAT_DARK = "Oscuros";
    public static final String CAT_LIGHT = "Claros";
    public static final String CAT_PASTEL = "Pastel suave";

    public static final class Theme {
        public final String name;
        public final String category;
        public final boolean isLight;
        public final int bg;
        public final int sidebar;
        public final int card;
        public final int inputBg;
        public final int border;
        public final int text;
        public final int muted;
        public final int accent;
        public final int secondary;
        public final int accentFg;
        public final int accentSoftBg;
        public final int dangerBg;
        public final int dangerFg;

        public Theme(
            String name, String category,
            String bgHex, String surfaceHex, String textHex, String primaryHex, String secondaryHex
        ) {
            this.name = name;
            this.category = category;
            this.bg = Color.parseColor(bgHex);
            int surface = Color.parseColor(surfaceHex);
            this.text = Color.parseColor(textHex);
            this.accent = Color.parseColor(primaryHex);
            this.secondary = Color.parseColor(secondaryHex);
            this.isLight = luminance(this.bg) > 0.55;
            this.sidebar = surface;
            this.card = surface;
            this.inputBg = isLight ? blend(surface, Color.WHITE, 0.45f) : blend(this.bg, surface, 0.55f);
            this.border = blend(surface, this.text, isLight ? 0.14f : 0.16f);
            this.muted = blend(this.text, this.bg, 0.36f);
            this.accentFg = luminance(this.accent) > 0.60 ? Color.parseColor("#111318") : Color.WHITE;
            this.accentSoftBg = blend(this.bg, this.accent, isLight ? 0.18f : 0.22f);
            this.dangerBg = Color.parseColor(isLight ? "#FCE7E9" : "#361B22");
            this.dangerFg = Color.parseColor(isLight ? "#C62828" : "#FF6B81");
        }
    }

    public static final Theme[] ALL = {
        // Oscuros (20)
        new Theme("Carbón Neón", CAT_DARK, "#121212", "#1E1E1E", "#EAEAEA", "#00E5FF", "#FF4081"),
        new Theme("Medianoche", CAT_DARK, "#0B1020", "#151C32", "#E1E7F5", "#6C8CFF", "#B48CFF"),
        new Theme("Bosque Nocturno", CAT_DARK, "#0F1A14", "#18271E", "#DCE8DF", "#5FD38D", "#D9B86C"),
        new Theme("Obsidiana", CAT_DARK, "#0D0D0F", "#19191D", "#F2F2F2", "#8B5CF6", "#22D3EE"),
        new Theme("Brasa", CAT_DARK, "#1A1110", "#271A18", "#F1E3DD", "#FF6B35", "#FFC15E"),
        new Theme("Abismo", CAT_DARK, "#06141B", "#0E232E", "#D5ECF2", "#1FB6C9", "#7EE8B5"),
        new Theme("Vino Tinto", CAT_DARK, "#1B0E14", "#2A1620", "#F3E1E8", "#E0527A", "#F2A65A"),
        new Theme("Synthwave", CAT_DARK, "#1A1033", "#261847", "#F4E9FF", "#FF2E97", "#2DE2E6"),
        new Theme("Grafito", CAT_DARK, "#1C1F24", "#272B32", "#D7DAE0", "#61AFEF", "#98C379"),
        new Theme("Café Espresso", CAT_DARK, "#17120F", "#231C17", "#EBDFD3", "#C8905A", "#8FB996"),
        new Theme("Aurora", CAT_DARK, "#0C1418", "#152228", "#E0F2EF", "#4FFFB0", "#9D7BFF"),
        new Theme("Terminal", CAT_DARK, "#050805", "#0E150E", "#C8F7C5", "#39FF14", "#A3E635"),
        new Theme("Nebulosa", CAT_DARK, "#130F26", "#1F1A3A", "#E8E4FA", "#A78BFA", "#F472B6"),
        new Theme("Acero Azul", CAT_DARK, "#10171F", "#1A2430", "#D6E0EA", "#4C9BE8", "#94B4D1"),
        new Theme("Oro Negro", CAT_DARK, "#0E0E0C", "#1A1915", "#EFEAD8", "#D4AF37", "#B8975A"),
        new Theme("Cereza Eléctrica", CAT_DARK, "#140A0C", "#211114", "#FAE8EA", "#FF3B5C", "#FF8FA3"),
        new Theme("Musgo", CAT_DARK, "#171A12", "#22261A", "#E3E6D3", "#A3B65C", "#D9925B"),
        new Theme("Tinta China", CAT_DARK, "#111118", "#1C1C27", "#DCDCE5", "#E85D4A", "#7A9CC6"),
        new Theme("Glaciar Nocturno", CAT_DARK, "#161C26", "#212A37", "#E5EDF5", "#88C9E8", "#A8D8C8"),
        new Theme("Ultravioleta", CAT_DARK, "#0F0720", "#1B0F35", "#EDE5FF", "#9B30FF", "#00F5D4"),

        // Claros (5)
        new Theme("Nieve", CAT_LIGHT, "#FFFFFF", "#F4F6F8", "#1A1D21", "#2563EB", "#7C3AED"),
        new Theme("Papel", CAT_LIGHT, "#FCFAF5", "#F2EEE4", "#2B2A27", "#B45309", "#0F766E"),
        new Theme("Menta Fresca", CAT_LIGHT, "#F7FDFB", "#E8F7F1", "#10261F", "#059669", "#0284C7"),
        new Theme("Cítrico", CAT_LIGHT, "#FFFDF5", "#FFF4D1", "#27200D", "#EA580C", "#CA8A04"),
        new Theme("Cielo Abierto", CAT_LIGHT, "#F8FBFF", "#EAF2FD", "#0F1E33", "#0369A1", "#DB2777"),

        // Pastel suave (10)
        new Theme("Lavanda", CAT_PASTEL, "#EEEAF6", "#E3DDF0", "#3B3552", "#8E7CC3", "#C38EB4"),
        new Theme("Durazno", CAT_PASTEL, "#F8EAE1", "#F1DCCF", "#4A362E", "#D98E73", "#C9A66B"),
        new Theme("Salvia", CAT_PASTEL, "#E8EEE6", "#DAE4D7", "#2F3D32", "#7A9E7E", "#B5A27A"),
        new Theme("Algodón de Azúcar", CAT_PASTEL, "#F6E8EF", "#EFD9E5", "#46303D", "#CF7FA5", "#7FA9CF"),
        new Theme("Brisa", CAT_PASTEL, "#E5EFF4", "#D5E5ED", "#2B3C47", "#6A9FB8", "#8FBFAE"),
        new Theme("Vainilla", CAT_PASTEL, "#F5F0DF", "#ECE4CB", "#423C28", "#BFA14A", "#9AAE7A"),
        new Theme("Pistache", CAT_PASTEL, "#EBF1DD", "#DFE8CA", "#353D25", "#8FAA55", "#D4927A"),
        new Theme("Coral Suave", CAT_PASTEL, "#F7E6E3", "#F0D5D1", "#4A2F2D", "#D9746C", "#6FA8A0"),
        new Theme("Lila Niebla", CAT_PASTEL, "#ECE8EE", "#E0DAE4", "#3A3540", "#9A82A8", "#7F93B5"),
        new Theme("Arena Rosada", CAT_PASTEL, "#F1E7E2", "#E7D9D2", "#43352F", "#B98478", "#8C9A86")
    };

    private UiThemes() {}

    private static double luminance(int color) {
        return (0.299 * Color.red(color) + 0.587 * Color.green(color) + 0.114 * Color.blue(color)) / 255.0;
    }

    private static int blend(int c1, int c2, float t) {
        int r = Math.round(Color.red(c1) + (Color.red(c2) - Color.red(c1)) * t);
        int g = Math.round(Color.green(c1) + (Color.green(c2) - Color.green(c1)) * t);
        int b = Math.round(Color.blue(c1) + (Color.blue(c2) - Color.blue(c1)) * t);
        return Color.rgb(clamp(r), clamp(g), clamp(b));
    }

    private static int clamp(int v) {
        return Math.max(0, Math.min(255, v));
    }

    public static Theme byName(String name) {
        if (name != null) {
            for (Theme t : ALL) {
                if (t.name.equals(name)) return t;
            }
        }
        return byNameOrDefault(DEFAULT_ANDROID_THEME);
    }

    private static Theme byNameOrDefault(String name) {
        for (Theme t : ALL) {
            if (t.name.equals(name)) return t;
        }
        return ALL[0];
    }

    public static Theme loadSaved(Context context) {
        SharedPreferences sp = context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        return byName(sp.getString(KEY_THEME, DEFAULT_ANDROID_THEME));
    }

    public static void save(Context context, String themeName) {
        SharedPreferences sp = context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        sp.edit().putString(KEY_THEME, byName(themeName).name).commit();
    }
}
