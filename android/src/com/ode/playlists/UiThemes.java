package com.ode.playlists;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;

/**
 * All 18 Ode UI themes synchronized with desktop (lilt/ui_themes.py),
 * defaulting to Minimal Light (Reference Image 1 aesthetic) on Android.
 */
public final class UiThemes {
    private static final String PREFS = "ode_theme_prefs";
    private static final String KEY_THEME = "ui_theme";
    public static final String DEFAULT_ANDROID_THEME = "Minimal Light";

    public static final class Theme {
        public final String name;
        public final boolean isLight;
        public final int bg;
        public final int sidebar;
        public final int card;
        public final int inputBg;
        public final int border;
        public final int text;
        public final int muted;
        public final int accent;
        public final int accentFg;
        public final int accentSoftBg;
        public final int dangerBg;
        public final int dangerFg;

        public Theme(
            String name, boolean isLight,
            String bg, String sidebar, String card, String inputBg, String border,
            String text, String muted, String accent, String accentFg, String accentSoftBg,
            String dangerBg, String dangerFg
        ) {
            this.name = name;
            this.isLight = isLight;
            this.bg = Color.parseColor(bg);
            this.sidebar = Color.parseColor(sidebar);
            this.card = Color.parseColor(card);
            this.inputBg = Color.parseColor(inputBg);
            this.border = Color.parseColor(border);
            this.text = Color.parseColor(text);
            this.muted = Color.parseColor(muted);
            this.accent = Color.parseColor(accent);
            this.accentFg = Color.parseColor(accentFg);
            this.accentSoftBg = Color.parseColor(accentSoftBg);
            this.dangerBg = Color.parseColor(dangerBg);
            this.dangerFg = Color.parseColor(dangerFg);
        }
    }

    public static final Theme[] ALL = {
        new Theme(
            "Minimal Light", true,
            "#FFFFFF", "#F4F4F4", "#FFFFFF", "#F3F3F3", "#E0E0E0",
            "#111111", "#6E6E6E", "#111111", "#FFFFFF", "#EAEAEA",
            "#FDECEC", "#C62828"
        ),
        new Theme(
            "Midnight Purple", false,
            "#0E1019", "#151726", "#181B2C", "#1E2236", "#262A42",
            "#F3F4FA", "#8B90B2", "#5B5CE6", "#FFFFFF", "#25274D",
            "#351B28", "#FF6B81"
        ),
        new Theme(
            "Spotify Obsidian", false,
            "#090B0E", "#0F1217", "#13171E", "#0C0F14", "#1F2530",
            "#F3F4F6", "#8E98A8", "#1ED760", "#06120A", "#162B1E",
            "#29181B", "#FCA5A5"
        ),
        new Theme(
            "Catppuccin Mocha", false,
            "#11111B", "#181825", "#1E1E2E", "#181825", "#313244",
            "#CDD6F4", "#A6ADC8", "#CBA6F7", "#11111B", "#2A2438",
            "#361E27", "#F38BA8"
        ),
        new Theme(
            "Catppuccin Latte", true,
            "#EFF1F5", "#E6E9EF", "#FFFFFF", "#F8FAFC", "#CCD0DA",
            "#4C4F69", "#6C6F85", "#8839EF", "#FFFFFF", "#EAE0FA",
            "#F8DCE0", "#D20F39"
        ),
        new Theme(
            "Tokyo Night", false,
            "#16161E", "#1A1B26", "#1F2335", "#16161E", "#292E42",
            "#C0CAF5", "#7AA2F7", "#7AA2F7", "#15161E", "#232B42",
            "#341E28", "#F7768E"
        ),
        new Theme(
            "Dracula", false,
            "#1E1F29", "#242633", "#282A36", "#1E1F29", "#44475A",
            "#F8F8F2", "#A4B0D6", "#BD93F9", "#1E1F29", "#342C4A",
            "#3B1F2B", "#FF5555"
        ),
        new Theme(
            "Nord", false,
            "#242933", "#2E3440", "#3B4252", "#2E3440", "#4C566A",
            "#ECEFF4", "#A3B1C6", "#88C0D0", "#242933", "#354652",
            "#42282D", "#BF616A"
        ),
        new Theme(
            "Gruvbox Dark", false,
            "#1D2021", "#282828", "#32302F", "#282828", "#504945",
            "#EBDBB2", "#A89984", "#FABD2F", "#1D2021", "#3D3522",
            "#3C2222", "#FB4934"
        ),
        new Theme(
            "One Dark Pro", false,
            "#21252B", "#282C34", "#2C313C", "#21252B", "#3E4451",
            "#ABB2BF", "#7F848E", "#61AFEF", "#181C22", "#243445",
            "#3A2326", "#E06C75"
        ),
        new Theme(
            "Monokai Pro", false,
            "#221F22", "#2D2A2E", "#363338", "#221F22", "#49464B",
            "#FCFCFA", "#939293", "#FFD866", "#221F22", "#3F3828",
            "#3F2429", "#FF6188"
        ),
        new Theme(
            "Rosé Pine", false,
            "#191724", "#1F1D2E", "#26233A", "#191724", "#403D52",
            "#E0DEF4", "#908CAA", "#EBBCBA", "#191724", "#382B36",
            "#3A202D", "#EB6F92"
        ),
        new Theme(
            "Everforest Dark", false,
            "#232A2E", "#2D353B", "#343F44", "#232A2E", "#475258",
            "#D3C6AA", "#9DA9A0", "#A7C080", "#232A2E", "#323F33",
            "#402A2C", "#E67E80"
        ),
        new Theme(
            "Kanagawa", false,
            "#16161D", "#1F1F28", "#2A2A37", "#16161D", "#363646",
            "#DCD7BA", "#9CABCA", "#7E9CD8", "#16161D", "#252C3D",
            "#3B2228", "#E46876"
        ),
        new Theme(
            "SynthWave '84", false,
            "#1A1528", "#241B35", "#2B213A", "#1A1528", "#463465",
            "#F4EEF8", "#B5A5D6", "#FF7EDB", "#1A1528", "#3E2347",
            "#421D32", "#FE4450"
        ),
        new Theme(
            "GitHub Dark Dimmed", false,
            "#1C2128", "#22272E", "#2D333B", "#1C2128", "#373E47",
            "#ADBAC7", "#768390", "#539BF5", "#1C2128", "#223247",
            "#3C2326", "#F47067"
        ),
        new Theme(
            "Ayu Mirage", false,
            "#171B24", "#1F2430", "#242B38", "#171B24", "#333C4D",
            "#CBCCC6", "#707A8C", "#FFCC66", "#171B24", "#383226",
            "#3C2428", "#F28779"
        ),
        new Theme(
            "Solarized Light", true,
            "#FDF6E3", "#EEE8D5", "#F5EFDC", "#FFFFFF", "#D6CEB8",
            "#073642", "#586E75", "#268BD2", "#FFFFFF", "#DCEBF5",
            "#F8DFDC", "#DC322F"
        )
    };

    private UiThemes() {}

    public static Theme byName(String name) {
        if (name != null) {
            for (Theme t : ALL) {
                if (t.name.equals(name)) return t;
            }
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
