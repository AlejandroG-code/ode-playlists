package com.ode.playlists;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.text.Editable;
import android.text.InputType;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.BaseAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private static final int REQ_NOTIF_PERM = 5001;

    private static final int TAB_CREATE = 0;
    private static final int TAB_COMBINE = 1;
    private static final int TAB_MYLIST = 2;
    private static final int TAB_LIBRARY = 3;
    private static final int TAB_SETTINGS = 4;

    private static final String[] HEADER_TITLES = {
        "Crear",
        "Combinar",
        "Mi Lista",
        "Biblioteca",
        "Ajustes"
    };

    private static final String[] HEADER_SUBS = {
        "Toca una vibra o artista y crea tu playlist",
        "Elige tus playlists para juntarlas sin repetidas",
        "Tu lista lista para guardar en Spotify",
        "Tus estadísticas, playlists y buscador",
        "Tema, cuenta, filtros y actualizaciones"
    };

    // Visual mood presets (zero typing needed!)
    private static final String[][] MOODS = {
        {"🌙", "CHILL", "late night chill indie"},
        {"⚡", "ENERGÍA", "energetic workout hip hop"},
        {"🎧", "ENFOQUE", "lo-fi study focus ambient"},
        {"💔", "NOSTALGIA", "sad indie acoustic"},
        {"🎉", "FIESTA", "party pop reggaeton dance"},
        {"🎲", "SORPRÉNDEME", "__RANDOM__"}
    };

    private SpotifyApi api;
    private AppUpdater updater;
    private PlaylistEngine.BlacklistStore blacklist;
    private UiThemes.Theme theme;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final ExecutorService suggestExecutor = Executors.newSingleThreadExecutor();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private Runnable pendingSuggestRunnable = null;
    private int suggestSeq = 0;

    // App state
    private List<Models.Playlist> playlists = new ArrayList<>();
    private final Set<String> excludedPlaylistIds = new HashSet<>();
    private final Set<String> dismissedIds = new HashSet<>();
    private Models.ExplicitMode explicitMode = Models.ExplicitMode.ANY;

    private List<Models.Track> previewTracks = new ArrayList<>();
    private List<Models.Track> reserveTracks = new ArrayList<>();
    private Models.QueryResult lastLibraryResult = null;
    private AppUpdater.ReleaseInfo availableUpdate = null;
    private boolean pendingInstallAfterPermission = false;
    private boolean busy = false;
    private int currentTab = TAB_CREATE;

    // Create (Discover) simple tap state
    private final Set<Integer> selectedMoodIndices = new LinkedHashSet<>();
    private final Set<String> selectedArtistSeeds = new LinkedHashSet<>();
    private final List<String> customAddedArtists = new ArrayList<>();
    private String createMode = "normal"; // normal | deep | radar
    private int createCount = 30;
    private String extraSeedText = "";

    // Combine state
    private final Set<String> selectedCombineIds = new LinkedHashSet<>();
    private String combineOp = "union";
    private boolean combineShuffle = false;
    private boolean combineInterleave = true;

    // Export state
    private String exportMode = "create";
    private String targetPlaylistId = "";
    private String targetPlaylistName = "";
    private String lastExportName = "";
    private String lastMyListSub = "Crea o combina canciones y aparecerán aquí.";

    // Header & chrome views
    private LinearLayout headerBanner;
    private TextView headerTitle;
    private TextView headerSub;
    private Button headerActionBtn;
    private ProgressBar progressBar;
    private LinearLayout updateBanner;
    private TextView updateBannerText;
    private LinearLayout errorBanner;
    private TextView errorText;
    private LinearLayout bottomDock;
    private final View[] pages = new View[5];
    private final LinearLayout[] dockTiles = new LinearLayout[5];
    private final TextView[] dockIcons = new TextView[5];
    private final TextView[] dockLabels = new TextView[5];

    // Page 0: Create
    private final LinearLayout[] moodCards = new LinearLayout[MOODS.length];
    private HorizontalScrollView artistAvatarsScroll;
    private LinearLayout artistAvatarsRow;
    private EditText extraSeedInput;
    private LinearLayout artistSuggestionsBox;
    private Button modeNormalBtn;
    private Button modeDeepBtn;
    private Button modeRadarBtn;
    private final Button[] countBtns = new Button[4];
    private final int[] countVals = {15, 30, 50, 100};
    private Button createCtaBtn;

    // Page 1: Combine
    private Button opUnionBtn;
    private Button opInterBtn;
    private Button opDiffBtn;
    private ListView combineListView;
    private TextView combineEmptyView;
    private CombineAdapter combineAdapter;
    private Button combineShuffleBtn;
    private Button combineInterleaveBtn;
    private Button combineCtaBtn;

    // Page 2: My List
    private TextView myListSub;
    private ListView myListView;
    private TextView myListEmptyView;
    private TrackListAdapter myListAdapter;
    private Button saveModeNewBtn;
    private Button saveModeAppendBtn;
    private Button saveModeSyncBtn;
    private EditText exportNameInput;
    private Button targetPlBtn;
    private CheckBox dryRunChk;
    private Button exportCtaBtn;

    // Page 3: Library + Real Stats Bar Chart
    private TextView statPlsNum;
    private TextView statTracksNum;
    private TextView statArtistsNum;
    private PlaylistBarChartView barChartView;
    private EditText queryInput;
    private Button libChipTopArtist;
    private TextView summaryLabel;
    private Button sendToMyListBtn;
    private Button copyBtn;
    private ListView libraryList;
    private TextView libraryEmptyView;
    private LibraryAdapter libraryAdapter;

    // Page 4: Settings (Image 1 Settings Screen!)
    private TextView settingsAvatar;
    private TextView settingsUserName;
    private TextView settingsUserSub;
    private TextView settingsThemeVal;
    private TextView settingsSyncVal;
    private TextView settingsExplicitVal;
    private TextView settingsExcludedVal;
    private TextView settingsBlacklistVal;
    private TextView settingsUpdateBadge;
    private TextView settingsAccountVal;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        theme = UiThemes.loadSaved(this);
        configureSystemBars();

        api = new SpotifyApi(this);
        updater = new AppUpdater(this);
        blacklist = new PlaylistEngine.BlacklistStore(this);
        playlists = api.loadCache();

        // Pre-select Chill mood if nothing selected so user sees how selection works immediately
        if (selectedMoodIndices.isEmpty()) selectedMoodIndices.add(0);

        buildUi();
        refreshAllState();

        if (!playlists.isEmpty()) {
            showPlaylistsOverview();
        } else {
            updateLibraryEmptyState();
        }
        selectTab(TAB_CREATE);
        handleIntent(getIntent());

        // Automatic zero-config OTA updates
        AppUpdater.scheduleBackgroundChecks(this);
        requestNotificationPermissionIfNeeded();
        if (updater.shouldAutoCheckOnLaunch()) {
            checkUpdatesAsync(true);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (pendingInstallAfterPermission && getPackageManager().canRequestPackageInstalls()) {
            pendingInstallAfterPermission = false;
            try {
                updater.launchInstaller(this);
            } catch (Exception e) {
                showError("No se pudo abrir el instalador: " + safeMsg(e));
            }
        }
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        if (pendingSuggestRunnable != null) mainHandler.removeCallbacks(pendingSuggestRunnable);
        executor.shutdownNow();
        suggestExecutor.shutdownNow();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIntent(intent);
    }

    private void handleIntent(Intent intent) {
        if (intent == null) return;
        if (intent.getBooleanExtra(AppUpdater.EXTRA_OPEN_UPDATE, false)) {
            intent.removeExtra(AppUpdater.EXTRA_OPEN_UPDATE);
            checkUpdatesAsync(false);
            return;
        }
        handleAuthIntent(intent);
    }

    private int headerBgColor() {
        // Light themes (like Minimal Light) get the iconic bold solid header from Image 1!
        return theme.isLight ? theme.accent : theme.sidebar;
    }

    private int headerFgColor() {
        return theme.isLight ? theme.accentFg : theme.text;
    }

    private boolean isColorLight(int color) {
        double lum = (0.299 * Color.red(color) + 0.587 * Color.green(color) + 0.114 * Color.blue(color)) / 255.0;
        return lum > 0.6;
    }

    private void configureSystemBars() {
        int topBg = headerBgColor();
        getWindow().setStatusBarColor(topBg);
        getWindow().setNavigationBarColor(theme.sidebar);
        boolean lightStatus = isColorLight(topBg);
        boolean lightNav = isColorLight(theme.sidebar);

        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            View decor = getWindow().getDecorView();
            decor.post(() -> {
                if (isFinishing() || isDestroyed()) return;
                WindowInsetsController ctrl = decor.getWindowInsetsController();
                if (ctrl != null) {
                    int st = lightStatus ? WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS : 0;
                    int nv = lightNav ? WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS : 0;
                    ctrl.setSystemBarsAppearance(st | nv,
                        WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                            | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
                }
            });
        } else {
            @SuppressWarnings("deprecation")
            int flags = lightStatus ? View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR : 0;
            getWindow().getDecorView().setSystemUiVisibility(flags);
        }
    }

    private int dialogThemeId() {
        return theme.isLight
            ? android.R.style.Theme_Material_Light_Dialog_Alert
            : android.R.style.Theme_Material_Dialog_Alert;
    }

    private void applyThemeLive(UiThemes.Theme next) {
        if (extraSeedInput != null) extraSeedText = extraSeedInput.getText().toString();
        if (exportNameInput != null) lastExportName = exportNameInput.getText().toString();

        UiThemes.save(this, next.name);
        this.theme = next;
        configureSystemBars();
        buildUi();
        refreshAllState();
        if (lastLibraryResult != null) applyLibraryResult(lastLibraryResult);
        else if (!playlists.isEmpty()) showPlaylistsOverview();
        else updateLibraryEmptyState();
        updateBannerState();
        selectTab(currentTab);
        toast("Tema: " + next.name);
    }

    // ── OAuth Callback ───────────────────────────────────────────────────────

    private void handleAuthIntent(Intent intent) {
        if (intent == null) return;
        Uri data = intent.getData();
        if (data == null || !"odeplaylists".equals(data.getScheme())) return;
        setIntent(new Intent(this, MainActivity.class));
        processCallbackUri(data);
    }

    private void processCallbackUri(Uri data) {
        String error = data.getQueryParameter("error");
        if (error != null && !error.isEmpty()) {
            showError("Spotify canceló o rechazó la autorización: " + error);
            return;
        }
        String code = data.getQueryParameter("code");
        if (code == null || code.trim().isEmpty()) {
            showError("El enlace de retorno no contiene un código válido.");
            return;
        }
        completeAuthExchange(code.trim(), data.getQueryParameter("state"));
    }

    private void completeAuthExchange(String code, String state) {
        clearError();
        setBusy(true, "Conectando con Spotify…");
        executor.execute(() -> {
            try {
                api.exchangeCode(code, state);
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    String who = api.getDisplayName();
                    toast("Conectado" + (who.isEmpty() ? "" : " como " + who));
                    syncPlaylists();
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    showError("Error al conectar: " + safeMsg(e));
                });
            }
        });
    }

    // ── Main UI Shell (Image 1 Rounded-Bottom Header + Clean Bottom Dock) ────

    private void buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(theme.bg);

        // Rounded-Bottom Top Header Banner (EXACT Image 1 Signature!)
        headerBanner = new LinearLayout(this);
        headerBanner.setOrientation(LinearLayout.VERTICAL);
        headerBanner.setBackground(roundedBottom(headerBgColor(), 24));
        headerBanner.setPadding(dp(20), dp(14), dp(16), dp(16));

        LinearLayout headerRow = new LinearLayout(this);
        headerRow.setOrientation(LinearLayout.HORIZONTAL);
        headerRow.setGravity(Gravity.CENTER_VERTICAL);

        LinearLayout titleCol = new LinearLayout(this);
        titleCol.setOrientation(LinearLayout.VERTICAL);

        headerTitle = new TextView(this);
        headerTitle.setText(HEADER_TITLES[currentTab]);
        headerTitle.setTextColor(headerFgColor());
        headerTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 22);
        headerTitle.setTypeface(Typeface.DEFAULT_BOLD);
        titleCol.addView(headerTitle);

        headerSub = new TextView(this);
        headerSub.setText(HEADER_SUBS[currentTab]);
        headerSub.setTextColor(withAlpha(headerFgColor(), 190));
        headerSub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        headerSub.setPadding(0, dp(2), 0, 0);
        titleCol.addView(headerSub);

        headerActionBtn = new Button(this);
        headerActionBtn.setText("🎨");
        headerActionBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        headerActionBtn.setTextColor(headerFgColor());
        headerActionBtn.setBackground(circleOutlined(Color.TRANSPARENT, withAlpha(headerFgColor(), 80), 1.2f));
        headerActionBtn.setPadding(0, 0, 0, 0);
        headerActionBtn.setMinWidth(0);
        headerActionBtn.setMinHeight(0);
        headerActionBtn.setOnClickListener(v -> showThemePickerDialog());

        headerRow.addView(titleCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        headerRow.addView(headerActionBtn, new LinearLayout.LayoutParams(dp(38), dp(38)));
        headerBanner.addView(headerRow);

        progressBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progressBar.setIndeterminate(true);
        progressBar.setVisibility(View.GONE);
        LinearLayout.LayoutParams progLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(4));
        progLp.topMargin = dp(8);
        headerBanner.addView(progressBar, progLp);

        root.addView(headerBanner, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Update Available Banner (automatic, 1-tap update!)
        updateBanner = new LinearLayout(this);
        updateBanner.setOrientation(LinearLayout.HORIZONTAL);
        updateBanner.setGravity(Gravity.CENTER_VERTICAL);
        updateBanner.setBackground(pillOutlined(theme.accentSoftBg, theme.accent, 14, 1.2f));
        updateBanner.setPadding(dp(14), dp(9), dp(10), dp(9));
        updateBanner.setVisibility(View.GONE);

        updateBannerText = new TextView(this);
        updateBannerText.setTextColor(theme.text);
        updateBannerText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
        updateBannerText.setTypeface(Typeface.DEFAULT_BOLD);

        Button bannerInstallBtn = makePillButton("Actualizar", true);
        bannerInstallBtn.setOnClickListener(v -> {
            if (availableUpdate != null && availableUpdate.updateAvailable) {
                downloadAndInstallUpdate(availableUpdate);
            }
        });

        LinearLayout.LayoutParams ubTxtLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        ubTxtLp.setMarginEnd(dp(8));
        updateBanner.addView(updateBannerText, ubTxtLp);
        updateBanner.addView(bannerInstallBtn, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        LinearLayout.LayoutParams ubLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        ubLp.setMargins(dp(16), dp(10), dp(16), 0);
        root.addView(updateBanner, ubLp);

        // Persistent Error Banner
        errorBanner = new LinearLayout(this);
        errorBanner.setOrientation(LinearLayout.HORIZONTAL);
        errorBanner.setGravity(Gravity.CENTER_VERTICAL);
        errorBanner.setBackground(pillOutlined(theme.dangerBg, theme.dangerFg, 14, 1.2f));
        errorBanner.setPadding(dp(12), dp(8), dp(8), dp(8));
        errorBanner.setVisibility(View.GONE);

        errorText = new TextView(this);
        errorText.setTextColor(theme.dangerFg);
        errorText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        errorText.setTextIsSelectable(true);

        Button dismissErrBtn = makePillButton("✕", false);
        dismissErrBtn.setOnClickListener(v -> clearError());

        LinearLayout.LayoutParams errTxtLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        errTxtLp.setMarginEnd(dp(8));
        errorBanner.addView(errorText, errTxtLp);
        errorBanner.addView(dismissErrBtn, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        LinearLayout.LayoutParams errLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        errLp.setMargins(dp(16), dp(8), dp(16), 0);
        root.addView(errorBanner, errLp);

        // 5-Page Stack
        FrameLayout stack = new FrameLayout(this);
        pages[TAB_CREATE] = buildCreatePage();
        pages[TAB_COMBINE] = buildCombinePage();
        pages[TAB_MYLIST] = buildMyListPage();
        pages[TAB_LIBRARY] = buildLibraryPage();
        pages[TAB_SETTINGS] = buildSettingsPage();

        for (View p : pages) {
            p.setVisibility(View.GONE);
            stack.addView(p, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        }
        root.addView(stack, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // Clean Floating Rounded-Square Bottom Dock
        View dockDivider = new View(this);
        dockDivider.setBackgroundColor(theme.border);
        root.addView(dockDivider, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));

        bottomDock = new LinearLayout(this);
        bottomDock.setOrientation(LinearLayout.HORIZONTAL);
        bottomDock.setBackgroundColor(theme.sidebar);
        bottomDock.setPadding(dp(10), dp(8), dp(10), dp(10));

        String[] icons = {"✦", "⇄", "♪", "◎", "⚙"};
        String[] labels = {"CREAR", "COMBINAR", "MI LISTA", "BIBLIO", "AJUSTES"};
        for (int i = 0; i < 5; i++) {
            final int idx = i;
            LinearLayout tile = new LinearLayout(this);
            tile.setOrientation(LinearLayout.VERTICAL);
            tile.setGravity(Gravity.CENTER);
            tile.setPadding(dp(4), dp(7), dp(4), dp(7));
            tile.setOnClickListener(v -> selectTab(idx));

            TextView ic = new TextView(this);
            ic.setText(icons[i]);
            ic.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
            ic.setGravity(Gravity.CENTER);
            tile.addView(ic);

            TextView lb = new TextView(this);
            lb.setText(labels[i]);
            lb.setTextSize(TypedValue.COMPLEX_UNIT_SP, 8.5f);
            lb.setTypeface(Typeface.DEFAULT_BOLD);
            lb.setLetterSpacing(0.05f);
            lb.setSingleLine(true);
            lb.setGravity(Gravity.CENTER);
            lb.setPadding(0, dp(2), 0, 0);
            tile.addView(lb);

            dockTiles[i] = tile;
            dockIcons[i] = ic;
            dockLabels[i] = lb;

            LinearLayout.LayoutParams tLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            if (i < 4) tLp.setMarginEnd(dp(6));
            bottomDock.addView(tile, tLp);
        }
        root.addView(bottomDock, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Edge-to-edge WindowInsets
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            int left = 0, top = 0, right = 0, bottom = 0;
            if (Build.VERSION.SDK_INT >= 30) {
                Insets bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime());
                left = bars.left;
                top = bars.top;
                right = bars.right;
                bottom = bars.bottom;
            } else {
                left = insets.getSystemWindowInsetLeft();
                top = insets.getSystemWindowInsetTop();
                right = insets.getSystemWindowInsetRight();
                bottom = insets.getSystemWindowInsetBottom();
            }
            headerBanner.setPadding(dp(20) + left, dp(12) + top, dp(16) + right, dp(14));
            bottomDock.setPadding(dp(10) + left, dp(8), dp(10) + right, dp(10) + bottom);
            return insets;
        });

        setContentView(root);
        root.requestApplyInsets();
    }

    private void selectTab(int idx) {
        currentTab = idx;
        hideKeyboard();
        headerTitle.setText(HEADER_TITLES[idx]);
        if (!busy) headerSub.setText(HEADER_SUBS[idx]);
        for (int i = 0; i < 5; i++) {
            pages[i].setVisibility(i == idx ? View.VISIBLE : View.GONE);
            boolean active = (i == idx);
            if (active) {
                dockTiles[i].setBackground(pillOutlined(theme.card, theme.accent, 14, 1.8f));
                dockIcons[i].setTextColor(theme.accent);
                dockLabels[i].setTextColor(theme.accent);
            } else {
                dockTiles[i].setBackground(pillOutlined(theme.card, theme.border, 14, 1.0f));
                dockIcons[i].setTextColor(theme.muted);
                dockLabels[i].setTextColor(theme.muted);
            }
        }
    }

    // ── Page 0: ✦ CREAR (Visual Mood Cards + Circular Artist Avatars!) ───────

    private View buildCreatePage() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(18), dp(14), dp(18), dp(20));

        // Step 1: 2-Column Visual Mood Category Grid (EXACT Image 2 "Categories"!)
        page.addView(makeStepLabel("1. ELIGE TU VIBRA"));

        for (int r = 0; r < MOODS.length; r += 2) {
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            LinearLayout.LayoutParams rLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            rLp.topMargin = dp(8);

            for (int c = 0; c < 2 && (r + c) < MOODS.length; c++) {
                final int idx = r + c;
                LinearLayout card = new LinearLayout(this);
                card.setOrientation(LinearLayout.HORIZONTAL);
                card.setGravity(Gravity.CENTER);
                card.setPadding(dp(10), dp(18), dp(10), dp(18));

                TextView tv = new TextView(this);
                tv.setText(MOODS[idx][0] + "  " + MOODS[idx][1]);
                tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
                tv.setTypeface(Typeface.DEFAULT_BOLD);
                tv.setLetterSpacing(0.06f);
                tv.setGravity(Gravity.CENTER);
                card.addView(tv);

                card.setOnClickListener(v -> {
                    if (idx == MOODS.length - 1) {
                        // "Sorpréndeme" toggles exclusively
                        selectedMoodIndices.clear();
                        selectedArtistSeeds.clear();
                        selectedMoodIndices.add(idx);
                    } else {
                        selectedMoodIndices.remove(MOODS.length - 1);
                        if (selectedMoodIndices.contains(idx)) selectedMoodIndices.remove(idx);
                        else selectedMoodIndices.add(idx);
                    }
                    refreshMoodCardsUi();
                    refreshArtistAvatarsUi();
                });

                moodCards[idx] = card;
                LinearLayout.LayoutParams cLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
                if (c == 0) cLp.setMarginEnd(dp(10));
                row.addView(card, cLp);
            }
            page.addView(row, rLp);
        }

        // Step 2: Circular Avatar Row of YOUR Top Artists (ranked by total songs across playlists!)
        TextView artStep = makeStepLabel("2. TUS ARTISTAS MÁS ESCUCHADOS");
        LinearLayout.LayoutParams asLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        asLp.topMargin = dp(18);
        page.addView(artStep, asLp);

        artistAvatarsScroll = new HorizontalScrollView(this);
        artistAvatarsScroll.setHorizontalScrollBarEnabled(false);
        artistAvatarsRow = new LinearLayout(this);
        artistAvatarsRow.setOrientation(LinearLayout.HORIZONTAL);
        artistAvatarsScroll.addView(artistAvatarsRow);
        LinearLayout.LayoutParams aScrLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        aScrLp.topMargin = dp(10);
        page.addView(artistAvatarsScroll, aScrLp);

        // Predictive artist search box + live autocomplete suggestions that add a new bolita!
        LinearLayout searchArtRow = new LinearLayout(this);
        searchArtRow.setOrientation(LinearLayout.HORIZONTAL);
        searchArtRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams exLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        exLp.topMargin = dp(10);

        extraSeedInput = makePillInput("Buscar y agregar otro artista…");
        extraSeedInput.setText(extraSeedText);
        extraSeedInput.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        extraSeedInput.setOnEditorActionListener((v, actionId, event) -> {
            String raw = extraSeedInput.getText().toString().trim();
            if (!raw.isEmpty()) {
                addCustomArtistDot(raw);
            }
            hideKeyboard();
            return true;
        });
        extraSeedInput.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                onArtistSearchChanged(s == null ? "" : s.toString());
            }
            @Override public void afterTextChanged(Editable s) {}
        });

        Button addArtBtn = makePillButton("+ Agregar", true);
        addArtBtn.setOnClickListener(v -> {
            String raw = extraSeedInput.getText().toString().trim();
            if (!raw.isEmpty()) {
                addCustomArtistDot(raw);
                hideKeyboard();
            }
        });

        LinearLayout.LayoutParams sInLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        sInLp.setMarginEnd(dp(8));
        searchArtRow.addView(extraSeedInput, sInLp);
        searchArtRow.addView(addArtBtn, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        page.addView(searchArtRow, exLp);

        // Live autocomplete predictions container (hidden when empty)
        artistSuggestionsBox = new LinearLayout(this);
        artistSuggestionsBox.setOrientation(LinearLayout.VERTICAL);
        artistSuggestionsBox.setBackground(pillOutlined(theme.card, theme.border, 16, 1.1f));
        artistSuggestionsBox.setPadding(dp(10), dp(4), dp(10), dp(4));
        artistSuggestionsBox.setVisibility(View.GONE);
        LinearLayout.LayoutParams sugLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sugLp.topMargin = dp(6);
        page.addView(artistSuggestionsBox, sugLp);

        // Step 3: Clean Mode + Track Count Pills
        TextView optStep = makeStepLabel("3. ESTILO Y CANTIDAD");
        LinearLayout.LayoutParams osLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        osLp.topMargin = dp(16);
        page.addView(optStep, osLp);

        LinearLayout modeRow = new LinearLayout(this);
        modeRow.setOrientation(LinearLayout.HORIZONTAL);
        modeNormalBtn = makePillButton("Mix", "normal".equals(createMode));
        modeNormalBtn.setOnClickListener(v -> setCreateMode("normal"));
        modeDeepBtn = makePillButton("Deep Cuts", "deep".equals(createMode));
        modeDeepBtn.setOnClickListener(v -> setCreateMode("deep"));
        modeRadarBtn = makePillButton("Estrenos", "radar".equals(createMode));
        modeRadarBtn.setOnClickListener(v -> setCreateMode("radar"));

        LinearLayout.LayoutParams mr1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        mr1.setMarginEnd(dp(6));
        modeRow.addView(modeNormalBtn, mr1);
        LinearLayout.LayoutParams mr2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        mr2.setMarginEnd(dp(6));
        modeRow.addView(modeDeepBtn, mr2);
        modeRow.addView(modeRadarBtn, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams modeRowLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        modeRowLp.topMargin = dp(8);
        page.addView(modeRow, modeRowLp);

        LinearLayout cntRow = new LinearLayout(this);
        cntRow.setOrientation(LinearLayout.HORIZONTAL);
        for (int i = 0; i < countVals.length; i++) {
            final int val = countVals[i];
            Button cb = makePillButton(val + " canciones", createCount == val);
            cb.setOnClickListener(v -> {
                createCount = val;
                refreshCountPillsUi();
            });
            countBtns[i] = cb;
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            if (i < countVals.length - 1) clp.setMarginEnd(dp(6));
            cntRow.addView(cb, clp);
        }
        LinearLayout.LayoutParams cntRowLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cntRowLp.topMargin = dp(8);
        page.addView(cntRow, cntRowLp);

        // Giant Rounded CTA Pill Button (EXACT Image 1 "START NOW"!)
        createCtaBtn = makeGiantPillCta("CREAR PLAYLIST");
        createCtaBtn.setOnClickListener(v -> onCreatePlaylistClicked());
        LinearLayout.LayoutParams ctaLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        ctaLp.topMargin = dp(20);
        page.addView(createCtaBtn, ctaLp);

        // Subtle secondary text action (like "GO BACK" in Image 1)
        TextView pasteLink = new TextView(this);
        pasteLink.setText("¿Tienes una lista escrita? Pegar canciones aquí");
        pasteLink.setGravity(Gravity.CENTER);
        pasteLink.setTextColor(theme.muted);
        pasteLink.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        pasteLink.setPadding(dp(8), dp(12), dp(8), dp(4));
        pasteLink.setOnClickListener(v -> showPasteSetlistDialog());
        page.addView(pasteLink);

        scroll.addView(page);
        return scroll;
    }

    private void setCreateMode(String mode) {
        createMode = mode;
        stylePillButton(modeNormalBtn, "normal".equals(mode));
        stylePillButton(modeDeepBtn, "deep".equals(mode));
        stylePillButton(modeRadarBtn, "radar".equals(mode));
    }

    private void refreshCountPillsUi() {
        for (int i = 0; i < countVals.length; i++) {
            if (countBtns[i] != null) stylePillButton(countBtns[i], createCount == countVals[i]);
        }
    }

    private void refreshMoodCardsUi() {
        for (int i = 0; i < MOODS.length; i++) {
            LinearLayout card = moodCards[i];
            if (card == null) continue;
            boolean sel = selectedMoodIndices.contains(i);
            card.setBackground(sel
                ? pillSolid(theme.accent, 18)
                : pillOutlined(theme.card, theme.border, 18, 1.2f));
            TextView tv = (TextView) card.getChildAt(0);
            tv.setTextColor(sel ? theme.accentFg : theme.text);
        }
    }

    private void refreshArtistAvatarsUi() {
        if (artistAvatarsRow == null) return;
        artistAvatarsRow.removeAllViews();

        List<Models.ArtistCount> ranked = LibraryQA.topArtistsByPlaylistSongs(playlists, 15);
        // Build ordered display list: custom-added artists first, then top artists by total playlist songs
        List<String[]> dots = new ArrayList<>();
        Set<String> seenKeys = new HashSet<>();

        // Map known counts so even custom-added artists show their real playlist count if present
        java.util.Map<String, Integer> allCounts = new java.util.HashMap<>();
        for (Models.ArtistCount ac : LibraryQA.topArtistsByPlaylistSongs(playlists, 0)) {
            allCounts.put(LibraryQA.normalize(ac.artist), ac.trackCount);
        }

        for (String custom : customAddedArtists) {
            String key = LibraryQA.normalize(custom);
            if (seenKeys.add(key)) {
                Integer cnt = allCounts.get(key);
                String badge = (cnt != null && cnt > 0) ? (cnt + " canc.") : "Agregado";
                dots.add(new String[]{custom, badge, "custom"});
            }
        }
        for (Models.ArtistCount ac : ranked) {
            String key = LibraryQA.normalize(ac.artist);
            if (seenKeys.add(key)) {
                dots.add(new String[]{ac.artist, ac.trackCount + " canc.", "top"});
            }
        }

        if (dots.isEmpty()) {
            TextView hint = new TextView(this);
            hint.setText("Conecta y lee tus playlists en Ajustes (o busca un artista abajo) para agregar bolitas.");
            hint.setTextColor(theme.muted);
            hint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
            hint.setPadding(dp(4), dp(8), dp(4), dp(8));
            artistAvatarsRow.addView(hint);
            return;
        }

        for (final String[] entry : dots) {
            final String artist = entry[0];
            final String subText = entry[1];
            final boolean isCustom = "custom".equals(entry[2]);
            boolean sel = selectedArtistSeeds.contains(artist);

            LinearLayout item = new LinearLayout(this);
            item.setOrientation(LinearLayout.VERTICAL);
            item.setGravity(Gravity.CENTER);
            item.setOnClickListener(v -> {
                selectedMoodIndices.remove(MOODS.length - 1);
                if (selectedArtistSeeds.contains(artist)) selectedArtistSeeds.remove(artist);
                else selectedArtistSeeds.add(artist);
                refreshMoodCardsUi();
                refreshArtistAvatarsUi();
            });
            if (isCustom) {
                item.setOnLongClickListener(v -> {
                    customAddedArtists.remove(artist);
                    selectedArtistSeeds.remove(artist);
                    refreshArtistAvatarsUi();
                    toast("Quitado: " + artist);
                    return true;
                });
            }

            TextView circle = new TextView(this);
            circle.setText(sel ? "✓" : initialsOf(artist));
            circle.setGravity(Gravity.CENTER);
            circle.setTextSize(TypedValue.COMPLEX_UNIT_SP, sel ? 18 : 14);
            circle.setTypeface(Typeface.DEFAULT_BOLD);
            circle.setTextColor(sel ? theme.accentFg : theme.text);
            circle.setBackground(sel
                ? circleOutlined(theme.accent, theme.accent, 1.6f)
                : circleOutlined(theme.card, isCustom ? theme.secondary : theme.text, 1.4f));
            item.addView(circle, new LinearLayout.LayoutParams(dp(56), dp(56)));

            TextView lbl = new TextView(this);
            lbl.setText(artist);
            lbl.setSingleLine(true);
            lbl.setEllipsize(TextUtils.TruncateAt.END);
            lbl.setGravity(Gravity.CENTER);
            lbl.setTextColor(sel ? theme.accent : theme.text);
            lbl.setTypeface(sel ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
            lbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
            lbl.setPadding(0, dp(4), 0, 0);
            item.addView(lbl, new LinearLayout.LayoutParams(dp(70), ViewGroup.LayoutParams.WRAP_CONTENT));

            TextView cntTv = new TextView(this);
            cntTv.setText(subText);
            cntTv.setSingleLine(true);
            cntTv.setGravity(Gravity.CENTER);
            cntTv.setTextColor(theme.muted);
            cntTv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 9.5f);
            item.addView(cntTv, new LinearLayout.LayoutParams(dp(70), ViewGroup.LayoutParams.WRAP_CONTENT));

            LinearLayout.LayoutParams iLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            iLp.setMarginEnd(dp(10));
            artistAvatarsRow.addView(item, iLp);
        }
    }

    private void onArtistSearchChanged(String raw) {
        if (pendingSuggestRunnable != null) {
            mainHandler.removeCallbacks(pendingSuggestRunnable);
            pendingSuggestRunnable = null;
        }
        final String q = raw == null ? "" : raw.trim();
        final int seq = ++suggestSeq;
        if (q.length() < 2) {
            if (artistSuggestionsBox != null) {
                artistSuggestionsBox.removeAllViews();
                artistSuggestionsBox.setVisibility(View.GONE);
            }
            return;
        }

        // 1. Instant local autocomplete from user's own playlists (0ms!)
        final List<Models.ArtistCount> localHits = LibraryQA.searchLocalArtists(q, playlists, 4);
        List<String[]> initial = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (Models.ArtistCount ac : localHits) {
            String key = LibraryQA.normalize(ac.artist);
            if (seen.add(key)) {
                initial.add(new String[]{ac.artist, ac.trackCount + " canc. en tus playlists"});
            }
        }
        renderArtistSuggestions(initial);

        // 2. Debounced live Spotify catalog autocomplete (300ms) for any artist outside your library
        if (!api.isConnected()) return;
        pendingSuggestRunnable = () -> suggestExecutor.execute(() -> {
            try {
                List<String> remote = api.searchArtistNames(q, 5);
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed() || seq != suggestSeq) return;
                    List<String[]> combined = new ArrayList<>(initial);
                    for (String name : remote) {
                        String key = LibraryQA.normalize(name);
                        if (seen.add(key)) {
                            combined.add(new String[]{name, "Spotify · Toca para agregar"});
                        }
                    }
                    renderArtistSuggestions(combined);
                });
            } catch (Exception ignored) {
            }
        });
        mainHandler.postDelayed(pendingSuggestRunnable, 300);
    }

    private void renderArtistSuggestions(List<String[]> items) {
        if (artistSuggestionsBox == null) return;
        artistSuggestionsBox.removeAllViews();
        if (items == null || items.isEmpty()) {
            artistSuggestionsBox.setVisibility(View.GONE);
            return;
        }
        artistSuggestionsBox.setVisibility(View.VISIBLE);
        int limit = Math.min(6, items.size());
        for (int i = 0; i < limit; i++) {
            final String artistName = items.get(i)[0];
            final String meta = items.get(i)[1];

            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setPadding(dp(6), dp(9), dp(6), dp(9));
            row.setOnClickListener(v -> {
                addCustomArtistDot(artistName);
                hideKeyboard();
            });

            TextView badge = new TextView(this);
            badge.setText(initialsOf(artistName));
            badge.setGravity(Gravity.CENTER);
            badge.setTextColor(theme.accentFg);
            badge.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
            badge.setTypeface(Typeface.DEFAULT_BOLD);
            badge.setBackground(circleOutlined(theme.accent, theme.accent, 1.0f));
            LinearLayout.LayoutParams bLp = new LinearLayout.LayoutParams(dp(30), dp(30));
            bLp.setMarginEnd(dp(10));
            row.addView(badge, bLp);

            LinearLayout col = new LinearLayout(this);
            col.setOrientation(LinearLayout.VERTICAL);
            TextView t1 = new TextView(this);
            t1.setText(artistName);
            t1.setTextColor(theme.text);
            t1.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.5f);
            t1.setTypeface(Typeface.DEFAULT_BOLD);
            col.addView(t1);

            TextView t2 = new TextView(this);
            t2.setText(meta);
            t2.setTextColor(theme.muted);
            t2.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
            col.addView(t2);
            row.addView(col, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

            TextView plus = new TextView(this);
            plus.setText("+");
            plus.setTextColor(theme.accent);
            plus.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
            plus.setTypeface(Typeface.DEFAULT_BOLD);
            plus.setPadding(dp(8), 0, dp(4), 0);
            row.addView(plus);

            artistSuggestionsBox.addView(row);
            if (i < limit - 1) {
                View sep = new View(this);
                sep.setBackgroundColor(theme.border);
                artistSuggestionsBox.addView(sep, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));
            }
        }
    }

    private void addCustomArtistDot(String rawName) {
        String clean = rawName == null ? "" : rawName.trim();
        if (clean.isEmpty()) return;
        String key = LibraryQA.normalize(clean);

        // If already in top artists or custom list, reuse its canonical name and select it
        String canonical = clean;
        for (Models.ArtistCount ac : LibraryQA.topArtistsByPlaylistSongs(playlists, 0)) {
            if (LibraryQA.normalize(ac.artist).equals(key)) {
                canonical = ac.artist;
                break;
            }
        }
        boolean existsInCustom = false;
        for (String existing : customAddedArtists) {
            if (LibraryQA.normalize(existing).equals(key)) {
                canonical = existing;
                existsInCustom = true;
                break;
            }
        }
        if (!existsInCustom) {
            customAddedArtists.add(0, canonical);
        }
        selectedMoodIndices.remove(MOODS.length - 1);
        selectedArtistSeeds.add(canonical);

        extraSeedText = "";
        if (extraSeedInput != null) extraSeedInput.setText("");
        if (artistSuggestionsBox != null) {
            artistSuggestionsBox.removeAllViews();
            artistSuggestionsBox.setVisibility(View.GONE);
        }
        refreshMoodCardsUi();
        refreshArtistAvatarsUi();
        if (artistAvatarsScroll != null) {
            artistAvatarsScroll.post(() -> artistAvatarsScroll.smoothScrollTo(0, 0));
        }
        toast("Agregado: " + canonical);
    }

    private static String initialsOf(String name) {
        if (name == null || name.trim().isEmpty()) return "?";
        String[] parts = name.trim().split("\\s+");
        if (parts.length == 1) {
            return parts[0].substring(0, Math.min(2, parts[0].length())).toUpperCase(Locale.ROOT);
        }
        return (parts[0].substring(0, 1) + parts[1].substring(0, 1)).toUpperCase(Locale.ROOT);
    }

    // ── Page 1: ⇄ COMBINAR ───────────────────────────────────────────────────

    private View buildCombinePage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(18), dp(12), dp(18), dp(12));

        LinearLayout opRow = new LinearLayout(this);
        opRow.setOrientation(LinearLayout.HORIZONTAL);
        opUnionBtn = makePillButton("Juntar todas", "union".equals(combineOp));
        opUnionBtn.setOnClickListener(v -> setCombineOp("union"));
        opInterBtn = makePillButton("En común", "intersection".equals(combineOp));
        opInterBtn.setOnClickListener(v -> setCombineOp("intersection"));
        opDiffBtn = makePillButton("1ª − resto", "difference".equals(combineOp));
        opDiffBtn.setOnClickListener(v -> setCombineOp("difference"));

        LinearLayout.LayoutParams o1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        o1.setMarginEnd(dp(6));
        opRow.addView(opUnionBtn, o1);
        LinearLayout.LayoutParams o2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        o2.setMarginEnd(dp(6));
        opRow.addView(opInterBtn, o2);
        opRow.addView(opDiffBtn, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        page.addView(opRow);

        FrameLayout listBox = new FrameLayout(this);
        combineListView = new ListView(this);
        combineListView.setDivider(new ColorDrawable(Color.TRANSPARENT));
        combineListView.setDividerHeight(dp(8));
        combineAdapter = new CombineAdapter();
        combineListView.setAdapter(combineAdapter);
        combineListView.setOnItemClickListener((parent, view, pos, id) -> {
            Models.Playlist pl = combineAdapter.getItem(pos);
            if (pl == null) return;
            if (selectedCombineIds.contains(pl.id)) selectedCombineIds.remove(pl.id);
            else selectedCombineIds.add(pl.id);
            combineAdapter.notifyDataSetChanged();
            updateCombineCtaLabel();
        });
        listBox.addView(combineListView, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        combineEmptyView = new TextView(this);
        combineEmptyView.setText("Aún no hay playlists cargadas.\nVe a Ajustes → Actualizar biblioteca.");
        combineEmptyView.setTextColor(theme.muted);
        combineEmptyView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        combineEmptyView.setGravity(Gravity.CENTER);
        listBox.addView(combineEmptyView, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER));

        LinearLayout.LayoutParams lLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        lLp.topMargin = dp(10);
        page.addView(listBox, lLp);

        LinearLayout opts = new LinearLayout(this);
        opts.setOrientation(LinearLayout.HORIZONTAL);
        combineShuffleBtn = makePillButton("Mezclar orden", combineShuffle);
        combineShuffleBtn.setOnClickListener(v -> {
            combineShuffle = !combineShuffle;
            stylePillButton(combineShuffleBtn, combineShuffle);
        });
        combineInterleaveBtn = makePillButton("Espaciar artistas", combineInterleave);
        combineInterleaveBtn.setOnClickListener(v -> {
            combineInterleave = !combineInterleave;
            stylePillButton(combineInterleaveBtn, combineInterleave);
        });
        LinearLayout.LayoutParams b1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        b1.setMarginEnd(dp(8));
        opts.addView(combineShuffleBtn, b1);
        opts.addView(combineInterleaveBtn, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams optsLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        optsLp.topMargin = dp(8);
        page.addView(opts, optsLp);

        combineCtaBtn = makeGiantPillCta("COMBINAR PLAYLISTS");
        combineCtaBtn.setOnClickListener(v -> onCombineClicked());
        LinearLayout.LayoutParams ctaLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        ctaLp.topMargin = dp(10);
        page.addView(combineCtaBtn, ctaLp);
        return page;
    }

    private void setCombineOp(String op) {
        combineOp = op;
        stylePillButton(opUnionBtn, "union".equals(op));
        stylePillButton(opInterBtn, "intersection".equals(op));
        stylePillButton(opDiffBtn, "difference".equals(op));
    }

    private void updateCombineCtaLabel() {
        int n = selectedCombineIds.size();
        combineCtaBtn.setText(n > 0 ? ("COMBINAR (" + n + " ELEGIDAS)") : "COMBINAR PLAYLISTS");
    }

    // ── Page 2: ♪ MI LISTA ───────────────────────────────────────────────────

    private View buildMyListPage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(18), dp(10), dp(18), dp(10));

        myListSub = new TextView(this);
        myListSub.setText(lastMyListSub);
        myListSub.setTextColor(theme.muted);
        myListSub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
        page.addView(myListSub);

        HorizontalScrollView toolsScroll = new HorizontalScrollView(this);
        toolsScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout toolsRow = new LinearLayout(this);
        toolsRow.setOrientation(LinearLayout.HORIZONTAL);

        Button interBtn = makeChip("Espaciar artistas");
        interBtn.setOnClickListener(v -> {
            if (previewTracks.isEmpty()) return;
            previewTracks = PlaylistEngine.smartInterleave(previewTracks);
            refreshMyListUi("Artistas espaciados.");
        });
        Button shufBtn = makeChip("Mezclar");
        shufBtn.setOnClickListener(v -> {
            if (previewTracks.isEmpty()) return;
            Collections.shuffle(previewTracks);
            refreshMyListUi("Lista mezclada.");
        });
        Button cpBtn = makeChip("Copiar");
        cpBtn.setOnClickListener(v -> copyTrackList(previewTracks));
        Button clrBtn = makeChip("Vaciar");
        clrBtn.setOnClickListener(v -> {
            previewTracks.clear();
            reserveTracks.clear();
            refreshMyListUi("Lista vacía.");
        });
        addChip(toolsRow, interBtn);
        addChip(toolsRow, shufBtn);
        addChip(toolsRow, cpBtn);
        addChip(toolsRow, clrBtn);
        toolsScroll.addView(toolsRow);
        LinearLayout.LayoutParams tLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        tLp.topMargin = dp(8);
        page.addView(toolsScroll, tLp);

        FrameLayout listBox = new FrameLayout(this);
        myListView = new ListView(this);
        myListView.setDivider(new ColorDrawable(theme.border));
        myListView.setDividerHeight(dp(1));
        myListAdapter = new TrackListAdapter();
        myListView.setAdapter(myListAdapter);
        myListView.setOnItemClickListener((parent, view, pos, id) -> {
            if (pos >= 0 && pos < previewTracks.size()) showTrackActionDialog(pos);
        });
        listBox.addView(myListView, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        myListEmptyView = new TextView(this);
        myListEmptyView.setText("Todavía no tienes canciones aquí.\nVe a Crear o Combinar para armar tu playlist.");
        myListEmptyView.setTextColor(theme.muted);
        myListEmptyView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        myListEmptyView.setGravity(Gravity.CENTER);
        myListEmptyView.setPadding(dp(20), dp(24), dp(20), dp(24));
        listBox.addView(myListEmptyView, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER));

        LinearLayout.LayoutParams boxLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        boxLp.topMargin = dp(8);
        page.addView(listBox, boxLp);

        // Save Card
        LinearLayout saveBox = new LinearLayout(this);
        saveBox.setOrientation(LinearLayout.VERTICAL);
        saveBox.setBackground(pillOutlined(theme.card, theme.border, 18, 1.1f));
        saveBox.setPadding(dp(12), dp(10), dp(12), dp(10));
        LinearLayout.LayoutParams sbLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sbLp.topMargin = dp(8);

        LinearLayout modeRow = new LinearLayout(this);
        modeRow.setOrientation(LinearLayout.HORIZONTAL);
        saveModeNewBtn = makePillButton("Nueva", "create".equals(exportMode));
        saveModeNewBtn.setOnClickListener(v -> setExportMode("create"));
        saveModeAppendBtn = makePillButton("Anexar", "append".equals(exportMode));
        saveModeAppendBtn.setOnClickListener(v -> setExportMode("append"));
        saveModeSyncBtn = makePillButton("Sync", "sync".equals(exportMode));
        saveModeSyncBtn.setOnClickListener(v -> setExportMode("sync"));

        LinearLayout.LayoutParams m1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        m1.setMarginEnd(dp(6));
        modeRow.addView(saveModeNewBtn, m1);
        LinearLayout.LayoutParams m2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        m2.setMarginEnd(dp(6));
        modeRow.addView(saveModeAppendBtn, m2);
        modeRow.addView(saveModeSyncBtn, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        saveBox.addView(modeRow);

        exportNameInput = makePillInput("Nombre de tu nueva playlist…");
        exportNameInput.setText(lastExportName);
        exportNameInput.setVisibility("create".equals(exportMode) ? View.VISIBLE : View.GONE);
        LinearLayout.LayoutParams enLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        enLp.topMargin = dp(8);
        saveBox.addView(exportNameInput, enLp);

        targetPlBtn = makePillButton(
            targetPlaylistName.isEmpty() ? "Elegir playlist destino ▾" : ("Destino: " + targetPlaylistName + " ▾"),
            false
        );
        targetPlBtn.setVisibility("create".equals(exportMode) ? View.GONE : View.VISIBLE);
        targetPlBtn.setOnClickListener(v -> showTargetPlaylistPicker());
        LinearLayout.LayoutParams tpLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        tpLp.topMargin = dp(8);
        saveBox.addView(targetPlBtn, tpLp);

        LinearLayout foot = new LinearLayout(this);
        foot.setOrientation(LinearLayout.HORIZONTAL);
        foot.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams fLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        fLp.topMargin = dp(8);

        dryRunChk = new CheckBox(this);
        dryRunChk.setText("Simular");
        dryRunChk.setTextColor(theme.text);
        dryRunChk.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);

        exportCtaBtn = makePillButton("GUARDAR EN SPOTIFY", true);
        exportCtaBtn.setOnClickListener(v -> onExportClicked());

        LinearLayout.LayoutParams drLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        drLp.setMarginEnd(dp(8));
        foot.addView(dryRunChk, drLp);
        foot.addView(exportCtaBtn, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        saveBox.addView(foot, fLp);

        page.addView(saveBox, sbLp);
        return page;
    }

    private void setExportMode(String mode) {
        exportMode = mode;
        stylePillButton(saveModeNewBtn, "create".equals(mode));
        stylePillButton(saveModeAppendBtn, "append".equals(mode));
        stylePillButton(saveModeSyncBtn, "sync".equals(mode));
        boolean isCreate = "create".equals(mode);
        exportNameInput.setVisibility(isCreate ? View.VISIBLE : View.GONE);
        targetPlBtn.setVisibility(isCreate ? View.GONE : View.VISIBLE);
    }

    // ── Page 3: ◎ BIBLIOTECA (Real Stats Bar Chart + Clean Hairline List) ────

    private View buildLibraryPage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(18), dp(12), dp(18), dp(8));

        // Real Stats Card (3 Bold Numbers + Real Vertical Bar Chart from Image 1!)
        LinearLayout statsCard = new LinearLayout(this);
        statsCard.setOrientation(LinearLayout.VERTICAL);
        statsCard.setBackground(pillOutlined(theme.card, theme.border, 18, 1.1f));
        statsCard.setPadding(dp(14), dp(12), dp(14), dp(10));

        LinearLayout numsRow = new LinearLayout(this);
        numsRow.setOrientation(LinearLayout.HORIZONTAL);
        statPlsNum = addBigStatCol(numsRow, "PLAYLISTS");
        statTracksNum = addBigStatCol(numsRow, "CANCIONES");
        statArtistsNum = addBigStatCol(numsRow, "ARTISTAS");
        statsCard.addView(numsRow);

        barChartView = new PlaylistBarChartView(this);
        barChartView.setTheme(theme);
        LinearLayout.LayoutParams bcLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(76));
        bcLp.topMargin = dp(8);
        statsCard.addView(barChartView, bcLp);
        page.addView(statsCard);

        // Search Bar (Image 3 style)
        LinearLayout searchRow = new LinearLayout(this);
        searchRow.setOrientation(LinearLayout.HORIZONTAL);
        searchRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams srLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        srLp.topMargin = dp(10);

        queryInput = makePillInput("Busca artista o canción…");
        queryInput.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        queryInput.setOnEditorActionListener((v, actionId, event) -> {
            hideKeyboard();
            runLibraryQuery(queryInput.getText().toString());
            return true;
        });

        Button searchBtn = makePillButton("Buscar", true);
        searchBtn.setOnClickListener(v -> {
            hideKeyboard();
            runLibraryQuery(queryInput.getText().toString());
        });

        LinearLayout.LayoutParams qLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        qLp.setMarginEnd(dp(8));
        searchRow.addView(queryInput, qLp);
        searchRow.addView(searchBtn, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        page.addView(searchRow, srLp);

        // Quick Filter Pills
        HorizontalScrollView chipsScroll = new HorizontalScrollView(this);
        chipsScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout chipsRow = new LinearLayout(this);
        chipsRow.setOrientation(LinearLayout.HORIZONTAL);

        Button chipPls = makeChip("Playlists");
        chipPls.setOnClickListener(v -> showPlaylistsOverview());
        Button chipArtists = makeChip("Artistas");
        chipArtists.setOnClickListener(v -> runLibraryQuery("¿Qué artistas tengo?"));
        libChipTopArtist = makeChip("Top Artista");
        libChipTopArtist.setOnClickListener(v -> {
            String top = LibraryQA.topArtist(playlists);
            runLibraryQuery("Dame todas las canciones que tenga de " + (top != null ? top : "Billie Eilish"));
        });
        addChip(chipsRow, chipPls);
        addChip(chipsRow, chipArtists);
        addChip(chipsRow, libChipTopArtist);
        chipsScroll.addView(chipsRow);
        LinearLayout.LayoutParams csLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        csLp.topMargin = dp(8);
        page.addView(chipsScroll, csLp);

        // Summary + Actions
        LinearLayout resBar = new LinearLayout(this);
        resBar.setOrientation(LinearLayout.HORIZONTAL);
        resBar.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams rbLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rbLp.topMargin = dp(8);
        rbLp.bottomMargin = dp(4);

        summaryLabel = new TextView(this);
        summaryLabel.setTextColor(theme.muted);
        summaryLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        summaryLabel.setTypeface(Typeface.DEFAULT_BOLD);

        sendToMyListBtn = makePillButton("→ Mi Lista", true);
        sendToMyListBtn.setVisibility(View.GONE);
        sendToMyListBtn.setOnClickListener(v -> sendLibraryMatchesToMyList());

        copyBtn = makeChip("Copiar");
        copyBtn.setVisibility(View.GONE);
        copyBtn.setOnClickListener(v -> copyLibraryResult());

        resBar.addView(summaryLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams smLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        smLp.setMarginStart(dp(6));
        resBar.addView(sendToMyListBtn, smLp);
        LinearLayout.LayoutParams cpLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cpLp.setMarginStart(dp(6));
        resBar.addView(copyBtn, cpLp);
        page.addView(resBar, rbLp);

        // Crisp Hairline-Separated List (EXACT Image 3 "Search Food" cleanliness!)
        FrameLayout box = new FrameLayout(this);
        libraryList = new ListView(this);
        libraryList.setDivider(new ColorDrawable(theme.border));
        libraryList.setDividerHeight(dp(1));
        libraryAdapter = new LibraryAdapter();
        libraryList.setAdapter(libraryAdapter);
        libraryList.setOnItemClickListener((parent, view, pos, id) -> onLibraryRowClicked(pos));
        box.addView(libraryList, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        libraryEmptyView = new TextView(this);
        libraryEmptyView.setTextColor(theme.muted);
        libraryEmptyView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        libraryEmptyView.setGravity(Gravity.CENTER);
        libraryEmptyView.setPadding(dp(20), dp(24), dp(20), dp(24));
        box.addView(libraryEmptyView, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER));

        page.addView(box, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        return page;
    }

    private TextView addBigStatCol(LinearLayout row, String label) {
        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setGravity(Gravity.CENTER);

        TextView num = new TextView(this);
        num.setText("0");
        num.setTextColor(theme.text);
        num.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        num.setTypeface(Typeface.DEFAULT_BOLD);
        col.addView(num);

        TextView lbl = new TextView(this);
        lbl.setText(label);
        lbl.setTextColor(theme.muted);
        lbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 9.5f);
        lbl.setLetterSpacing(0.06f);
        col.addView(lbl);

        row.addView(col, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        return num;
    }

    // ── Page 4: ⚙ AJUSTES (EXACT Image 1 "Settings" Screen!) ─────────────────

    private View buildSettingsPage() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(22), dp(18), dp(22), dp(24));
        page.setGravity(Gravity.CENTER_HORIZONTAL);

        // Centered Avatar + Name (EXACT Image 1 Settings header!)
        settingsAvatar = new TextView(this);
        settingsAvatar.setGravity(Gravity.CENTER);
        settingsAvatar.setTextSize(TypedValue.COMPLEX_UNIT_SP, 26);
        settingsAvatar.setTypeface(Typeface.DEFAULT_BOLD);
        settingsAvatar.setTextColor(theme.text);
        settingsAvatar.setBackground(pillOutlined(theme.card, theme.text, 18, 1.5f));
        settingsAvatar.setOnClickListener(v -> showConnectDialog());
        page.addView(settingsAvatar, new LinearLayout.LayoutParams(dp(68), dp(68)));

        settingsUserName = new TextView(this);
        settingsUserName.setGravity(Gravity.CENTER);
        settingsUserName.setTextColor(theme.text);
        settingsUserName.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        settingsUserName.setTypeface(Typeface.DEFAULT_BOLD);
        settingsUserName.setPadding(0, dp(10), 0, dp(2));
        page.addView(settingsUserName);

        settingsUserSub = new TextView(this);
        settingsUserSub.setGravity(Gravity.CENTER);
        settingsUserSub.setTextColor(theme.muted);
        settingsUserSub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        settingsUserSub.setPadding(0, 0, 0, dp(18));
        page.addView(settingsUserSub);

        // Clean Hairline Settings Rows (NO fake progress bars, ZERO repo input!)
        settingsThemeVal = addSettingsRow(page, "TEMA DE COLOR", theme.name, false, this::showThemePickerDialog);
        settingsSyncVal = addSettingsRow(page, "ACTUALIZAR BIBLIOTECA", "Leer playlists", false, this::syncPlaylists);
        addSettingsRow(page, "PEGAR LISTA DE TEXTO", "Abrir ›", false, this::showPasteSetlistDialog);
        settingsExplicitVal = addSettingsRow(page, "CONTENIDO EXPLÍCITO", "Indistinto", false, this::showFiltersDialog);
        settingsExcludedVal = addSettingsRow(page, "EXCLUIR PLAYLISTS", "0 activas", false, this::showFiltersDialog);
        settingsBlacklistVal = addSettingsRow(page, "LISTA NEGRA", "0 bloqueadas", false, this::showBlacklistDialog);
        settingsUpdateBadge = addSettingsRow(page, "ACTUALIZACIÓN", "v" + updater.getInstalledVersionName(), true, this::onSettingsUpdateRowClicked);
        addSettingsRow(page, "NOVEDADES (CHANGELOG)", "Ver cambios ›", false, this::showChangelogDialog);
        settingsAccountVal = addSettingsRow(page, "CUENTA SPOTIFY", "Configurar", false, this::showConnectDialog);

        scroll.addView(page);
        return scroll;
    }

    private TextView addSettingsRow(LinearLayout parent, String label, String value, boolean asBadge, Runnable onClick) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(2), dp(14), dp(2), dp(14));
        row.setOnClickListener(v -> onClick.run());

        TextView lbl = new TextView(this);
        lbl.setText(label);
        lbl.setTextColor(theme.text);
        lbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        lbl.setTypeface(Typeface.DEFAULT_BOLD);
        lbl.setLetterSpacing(0.05f);
        row.addView(lbl, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        TextView val = new TextView(this);
        val.setText(value);
        val.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        if (asBadge) {
            val.setTypeface(Typeface.DEFAULT_BOLD);
            val.setPadding(dp(12), dp(4), dp(12), dp(4));
            val.setBackground(pillOutlined(theme.inputBg, theme.border, 10, 1.0f));
            val.setTextColor(theme.text);
        } else {
            val.setTextColor(theme.muted);
        }
        row.addView(val);
        parent.addView(row, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        View line = new View(this);
        line.setBackgroundColor(theme.border);
        parent.addView(line, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));
        return val;
    }

    private void onSettingsUpdateRowClicked() {
        if (availableUpdate != null && availableUpdate.updateAvailable) {
            downloadAndInstallUpdate(availableUpdate);
        } else {
            checkUpdatesAsync(false);
        }
    }

    // ── Actions: Create / Combine / Paste / Export ───────────────────────────

    private void onCreatePlaylistClicked() {
        if (!requireConnected()) return;
        clearError();
        hideKeyboard();

        boolean isRandom = selectedMoodIndices.contains(MOODS.length - 1);
        List<String> seeds = new ArrayList<>();
        if (!isRandom) {
            seeds.addAll(selectedArtistSeeds);
            for (int idx : selectedMoodIndices) {
                if (idx >= 0 && idx < MOODS.length && !"__RANDOM__".equals(MOODS[idx][2])) {
                    seeds.add(MOODS[idx][2]);
                }
            }
            seeds.addAll(PlaylistEngine.parseCsvTokens(extraSeedInput.getText().toString()));
        }

        Models.FilterConfig cfg = new Models.FilterConfig(createCount, explicitMode);
        List<Models.Track> excluded = collectExcludedTracks(null);
        List<Models.Playlist> libSnap = new ArrayList<>(playlists);
        Set<String> dismSnap = new HashSet<>(dismissedIds);

        if ("deep".equals(createMode) || "radar".equals(createMode)) {
            List<String> artists = new ArrayList<>(selectedArtistSeeds);
            artists.addAll(PlaylistEngine.parseCsvTokens(extraSeedInput.getText().toString()));
            if (artists.isEmpty()) {
                String top = LibraryQA.topArtist(playlists);
                if (top != null) artists.add(top);
            }
            if (artists.isEmpty()) {
                showError("Toca al menos un artista arriba para explorar sus " + ("deep".equals(createMode) ? "Deep Cuts." : "estrenos."));
                return;
            }
            final List<String> finalArtists = artists;
            final boolean isDeep = "deep".equals(createMode);
            setBusy(true, isDeep ? "Explorando discografía…" : "Buscando estrenos recientes…");
            executor.execute(() -> {
                try {
                    Models.ProposalBundle bundle = isDeep
                        ? api.discoverDeepCuts(finalArtists, excluded, dismSnap, blacklist, cfg,
                            msg -> runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) headerSub.setText(msg); }))
                        : api.findNewReleases(finalArtists, 90, excluded, dismSnap, blacklist, cfg,
                            msg -> runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) headerSub.setText(msg); }));
                    runOnUiThread(() -> {
                        if (isFinishing() || isDestroyed()) return;
                        setBusy(false, null);
                        if (bundle.curation.tracks.isEmpty()) {
                            refreshAllState();
                            showError(isDeep
                                ? "No se encontraron canciones nuevas para esos artistas."
                                : "No hay lanzamientos en los últimos 90 días para: " + String.join(", ", finalArtists));
                        } else {
                            String prefix = isDeep ? "Deep Cuts — " : "Estrenos — ";
                            loadBundleIntoMyList(bundle, prefix + String.join(", ", finalArtists));
                        }
                    });
                } catch (Exception e) {
                    runOnUiThread(() -> {
                        if (isFinishing() || isDestroyed()) return;
                        setBusy(false, null);
                        refreshAllState();
                        showError("Error: " + safeMsg(e));
                    });
                }
            });
            return;
        }

        // Normal or Random mix
        setBusy(true, seeds.isEmpty() ? "Armando playlist sorpresa…" : "Buscando canciones…");
        executor.execute(() -> {
            try {
                Models.ProposalBundle bundle = api.discoverTracks(
                    seeds, excluded, libSnap, dismSnap, blacklist, cfg,
                    msg -> runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) headerSub.setText(msg); })
                );
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    String name = buildFriendlyPlaylistName(isRandom);
                    loadBundleIntoMyList(bundle, name);
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    showError("Error creando playlist: " + safeMsg(e));
                });
            }
        });
    }

    private String buildFriendlyPlaylistName(boolean isRandom) {
        if (isRandom) return "Ode — Sorpresa";
        List<String> parts = new ArrayList<>(selectedArtistSeeds);
        for (int idx : selectedMoodIndices) {
            if (idx >= 0 && idx < MOODS.length) parts.add(MOODS[idx][1]);
        }
        String extra = extraSeedInput.getText().toString().trim();
        if (!extra.isEmpty()) parts.add(extra);
        if (parts.isEmpty()) return "Ode — Mix";
        return "Ode — " + String.join(" · ", parts.subList(0, Math.min(2, parts.size())));
    }

    private void onCombineClicked() {
        if (selectedCombineIds.isEmpty()) {
            showError("Toca al menos una playlist para combinar.");
            return;
        }
        clearError();
        List<List<Models.Track>> groups = new ArrayList<>();
        List<String> names = new ArrayList<>();
        for (String id : selectedCombineIds) {
            Models.Playlist pl = findPlaylistByIdOrName(id, null);
            if (pl != null && !pl.tracks.isEmpty()) {
                groups.add(pl.tracks);
                names.add(pl.name);
            }
        }
        if (groups.isEmpty()) {
            showError("Esas playlists no tienen canciones leídas. Ve a Ajustes → Actualizar biblioteca.");
            return;
        }

        List<Models.Track> excluded = collectExcludedTracks(selectedCombineIds);
        List<Models.Track> candidates;
        if ("intersection".equals(combineOp)) {
            candidates = PlaylistEngine.setIntersection(groups);
        } else if ("difference".equals(combineOp)) {
            List<List<Models.Track>> sub = new ArrayList<>();
            for (int i = 1; i < groups.size(); i++) sub.add(groups.get(i));
            if (!excluded.isEmpty()) sub.add(excluded);
            candidates = PlaylistEngine.setDifference(groups.get(0), sub);
            excluded = Collections.emptyList();
        } else {
            candidates = PlaylistEngine.setUnion(groups);
        }

        if (combineShuffle) Collections.shuffle(candidates);
        else if (combineInterleave) candidates = PlaylistEngine.smartInterleave(candidates);

        Models.FilterConfig cfg = new Models.FilterConfig(Math.max(100, candidates.size()), explicitMode);
        Models.ProposalBundle bundle = PlaylistEngine.curateWithReserve(
            candidates, excluded, dismissedIds, blacklist, cfg
        );
        String suggested = names.size() == 1 ? (names.get(0) + " (Mix)") : ("Mix — " + names.get(0) + " + " + (names.size() - 1));
        loadBundleIntoMyList(bundle, suggested);
    }

    private void showPasteSetlistDialog() {
        EditText editor = new EditText(this);
        editor.setHint("1. Joji - SLOW DANCING IN THE DARK\n2. Radiohead - Weird Fishes");
        editor.setHintTextColor(theme.muted);
        editor.setTextColor(theme.text);
        editor.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.5f);
        editor.setGravity(Gravity.TOP | Gravity.START);
        editor.setMinLines(6);
        editor.setBackground(pillOutlined(theme.inputBg, theme.border, 14, 1.0f));
        editor.setPadding(dp(12), dp(10), dp(12), dp(10));
        editor.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);

        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Pegar lista de canciones")
            .setView(wrapDialogView(editor))
            .setPositiveButton("Buscar en Spotify", (d, w) -> {
                if (!requireConnected()) return;
                String raw = editor.getText().toString().trim();
                if (raw.isEmpty()) return;
                clearError();
                setBusy(true, "Buscando canciones en Spotify…");
                executor.execute(() -> {
                    try {
                        Models.ResolveResult res = api.resolveFreeform(raw, msg ->
                            runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) headerSub.setText(msg); })
                        );
                        runOnUiThread(() -> {
                            if (isFinishing() || isDestroyed()) return;
                            setBusy(false, null);
                            previewTracks = new ArrayList<>(res.matched);
                            reserveTracks = new ArrayList<>();
                            lastExportName = "Ode — Setlist";
                            exportNameInput.setText(lastExportName);
                            String sub = res.matched.size() + " encontradas"
                                + (res.unmatched.isEmpty() ? "" : (" · " + res.unmatched.size() + " no encontradas"));
                            refreshMyListUi(sub);
                            refreshAllState();
                            selectTab(TAB_MYLIST);
                        });
                    } catch (Exception e) {
                        runOnUiThread(() -> {
                            if (isFinishing() || isDestroyed()) return;
                            setBusy(false, null);
                            refreshAllState();
                            showError("Error buscando lista: " + safeMsg(e));
                        });
                    }
                });
            })
            .setNegativeButton("Cancelar", null)
            .show();
    }

    private void loadBundleIntoMyList(Models.ProposalBundle bundle, String suggestedName) {
        previewTracks = new ArrayList<>(bundle.curation.tracks);
        reserveTracks = new ArrayList<>(bundle.reserveTracks);
        lastExportName = suggestedName;
        exportNameInput.setText(suggestedName);
        Models.CurationResult c = bundle.curation;
        String sub = c.tracks.size() + " canciones listas"
            + (c.removedDuplicates > 0 ? (" · " + c.removedDuplicates + " repetidas quitadas") : "")
            + (reserveTracks.isEmpty() ? "" : (" · " + reserveTracks.size() + " de repuesto"));
        refreshMyListUi(sub);
        refreshAllState();
        selectTab(TAB_MYLIST);
    }

    private void onExportClicked() {
        if (!requireConnected()) return;
        if (previewTracks.isEmpty()) {
            showError("No hay canciones en Mi Lista para guardar.");
            return;
        }
        if (!"create".equals(exportMode) && targetPlaylistId.isEmpty()) {
            showTargetPlaylistPicker();
            return;
        }
        clearError();
        hideKeyboard();
        final List<Models.Track> snap = new ArrayList<>(previewTracks);
        final String mode = exportMode;
        final String plName = exportNameInput.getText().toString().trim();
        final String tgtId = targetPlaylistId;
        final String tgtName = targetPlaylistName;
        final boolean dryRun = dryRunChk.isChecked();

        setBusy(true, dryRun ? "Simulando…" : "Guardando en Spotify…");
        executor.execute(() -> {
            try {
                Models.ExportReport rep = api.exportTracks(snap, mode, plName, tgtId, tgtName, dryRun, msg ->
                    runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) headerSub.setText(msg); })
                );
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    String prefix = rep.dryRun ? "[SIMULACIÓN] " : "";
                    String msg = prefix + "\"" + rep.playlistName + "\": +" + rep.addedCount + " agregadas";
                    if (rep.skippedCount > 0) msg += " · " + rep.skippedCount + " ya estaban";
                    if (rep.removedCount > 0) msg += " · -" + rep.removedCount + " quitadas";
                    new AlertDialog.Builder(this, dialogThemeId())
                        .setTitle(rep.dryRun ? "Simulación" : "¡Guardado en Spotify!")
                        .setMessage(msg)
                        .setPositiveButton("Listo", null)
                        .show();
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    showError("Error guardando: " + safeMsg(e));
                });
            }
        });
    }

    private List<Models.Track> collectExcludedTracks(Set<String> ignoreIds) {
        List<Models.Track> out = new ArrayList<>();
        for (Models.Playlist pl : playlists) {
            if (!excludedPlaylistIds.contains(pl.id)) continue;
            if (ignoreIds != null && ignoreIds.contains(pl.id)) continue;
            out.addAll(pl.tracks);
        }
        return out;
    }

    // ── Library Handlers ─────────────────────────────────────────────────────

    private void showPlaylistsOverview() {
        queryInput.setText("");
        applyLibraryResult(LibraryQA.listPlaylistsResult(playlists));
    }

    private void runLibraryQuery(String text) {
        clearError();
        queryInput.setText(text);
        applyLibraryResult(LibraryQA.answer(text, playlists));
    }

    private void applyLibraryResult(Models.QueryResult res) {
        lastLibraryResult = res;
        summaryLabel.setText(res.summary);
        sendToMyListBtn.setVisibility(!res.matches.isEmpty() ? View.VISIBLE : View.GONE);
        copyBtn.setVisibility((!res.matches.isEmpty() || !res.artists.isEmpty() || !res.playlists.isEmpty())
            ? View.VISIBLE : View.GONE);
        libraryAdapter.setResult(res);
        libraryList.setSelection(0);
        updateLibraryEmptyState();
    }

    private void sendLibraryMatchesToMyList() {
        if (lastLibraryResult == null || lastLibraryResult.matches.isEmpty()) return;
        List<Models.Track> tracks = new ArrayList<>(lastLibraryResult.matches.size());
        for (Models.TrackMatch m : lastLibraryResult.matches) tracks.add(m.track);
        previewTracks = tracks;
        reserveTracks = new ArrayList<>();
        String subj = LibraryQA.extractSubject(queryInput.getText().toString());
        lastExportName = subj.isEmpty() ? "Ode — Biblioteca" : ("Ode — " + subj);
        exportNameInput.setText(lastExportName);
        refreshMyListUi(tracks.size() + " canciones desde Biblioteca");
        refreshAllState();
        selectTab(TAB_MYLIST);
    }

    private void onLibraryRowClicked(int position) {
        if (lastLibraryResult == null) return;
        if (!lastLibraryResult.playlists.isEmpty() && position < lastLibraryResult.playlists.size()) {
            Models.PlaylistCount pc = lastLibraryResult.playlists.get(position);
            Models.Playlist found = findPlaylistByIdOrName(pc.id, pc.name);
            if (found != null) {
                queryInput.setText("");
                applyLibraryResult(LibraryQA.tracksForPlaylist(found));
            }
            return;
        }
        if (!lastLibraryResult.artists.isEmpty() && position < lastLibraryResult.artists.size()) {
            runLibraryQuery("Canciones de " + lastLibraryResult.artists.get(position).artist);
            return;
        }
        if (!lastLibraryResult.matches.isEmpty() && position < lastLibraryResult.matches.size()) {
            openTrackInSpotify(lastLibraryResult.matches.get(position).track);
        }
    }

    // ── Dialogs (Theme Picker, Track Actions, Filters, Blacklist, Account) ───

    private void showChangelogDialog() {
        String log =
            "v1.7.0 — OTA instantáneo sin caché + Top Artistas y Autocompletado\n"
            + "• Fix de actualizaciones OTA: resuelve el commit exacto de GitHub (SHA) para evitar la caché de 5 min de raw.githubusercontent.com.\n"
            + "• Bolitas de artistas ordenadas por total de canciones en tus playlists, mostrando cuántas canciones tienes de cada artista.\n"
            + "• Buscador predictivo con autocompletado local + Spotify en vivo: toca un resultado para agregar su bolita al instante.\n\n"
            + "v1.6.0 — 35 temas exclusivos + Changelog\n"
            + "• Reemplazados todos los estilos por tus 35 paletas curadas: 20 Oscuros, 5 Claros y 10 Pastel suave (sincronizados con PC).\n"
            + "• Selector de temas agrupado por categoría con vista previa de color primario y secundario.\n"
            + "• Nuevo apartado de Novedades (Changelog) en Ajustes y CHANGELOG.md en el repo.\n\n"
            + "v1.5.0 — Rediseño UX ultra simple + OTA automático\n"
            + "• Pantalla Crear con tarjetas visuales de vibra (Chill, Energía, Enfoque, Nostalgia, Fiesta, Sorpréndeme) y avatares circulares de tus artistas.\n"
            + "• Gráfica real de barras verticales con tus playlists más grandes en Biblioteca.\n"
            + "• Pantalla Ajustes limpia y actualizaciones OTA automáticas sin configurar repositorio.\n\n"
            + "v1.4.0 — Dashboard morado PC + UI móvil\n"
            + "• Nuevo dashboard de 2 columnas en PC con Top Artistas, gráfica de Estadísticas y cuadrícula de Tus Playlists.\n\n"
            + "v1.3.0 — Actualizaciones OTA en Android\n"
            + "• Revisión en segundo plano, notificaciones y descarga/instalación directa dentro de la app.\n\n"
            + "v1.2.0 — Ode Playlist Studio completo en Android\n"
            + "• Portadas las funciones de escritorio: Descubrir, Deep Cuts, Estrenos 90d, Combinar (Unión/Intersección/Diferencia), Pegar Lista, Mi Lista, Filtros y Lista Negra.\n\n"
            + "v1.1.0 — Corrección API Spotify 2026 y estabilidad\n"
            + "• Migración a /playlists/{id}/items y /me/playlists, lectura de Canciones que te gustan, fix de crash en Android 8–12 y soporte edge-to-edge en Android 15.";

        ScrollView sc = new ScrollView(this);
        TextView tv = new TextView(this);
        tv.setText(log);
        tv.setTextColor(theme.text);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
        tv.setPadding(dp(20), dp(14), dp(20), dp(14));
        sc.addView(tv);

        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Novedades (Changelog)")
            .setView(sc)
            .setPositiveButton("Cerrar", null)
            .show();
    }

    private void showThemePickerDialog() {
        ScrollView scroll = new ScrollView(this);
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setPadding(dp(16), dp(10), dp(16), dp(10));

        final AlertDialog[] dlgRef = new AlertDialog[1];
        String[][] groups = {
            {UiThemes.CAT_DARK, "🌑  OSCUROS (20)"},
            {UiThemes.CAT_LIGHT, "☀️  CLAROS (5)"},
            {UiThemes.CAT_PASTEL, "🌸  PASTEL SUAVE (10)"}
        };
        for (String[] g : groups) {
            TextView catHdr = new TextView(this);
            catHdr.setText(g[1]);
            catHdr.setTextColor(theme.muted);
            catHdr.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
            catHdr.setTypeface(Typeface.DEFAULT_BOLD);
            catHdr.setLetterSpacing(0.08f);
            LinearLayout.LayoutParams chLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            chLp.topMargin = dp(8);
            chLp.bottomMargin = dp(6);
            list.addView(catHdr, chLp);

            for (final UiThemes.Theme t : UiThemes.ALL) {
                if (!g[0].equals(t.category)) continue;
                LinearLayout row = new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                row.setGravity(Gravity.CENTER_VERTICAL);
                row.setPadding(dp(12), dp(10), dp(12), dp(10));
                boolean isCurrent = t.name.equals(theme.name);
                row.setBackground(isCurrent
                    ? pillOutlined(t.bg, t.accent, 14, 2.0f)
                    : pillOutlined(t.bg, t.border, 14, 1.0f));

                View dot1 = new View(this);
                dot1.setBackground(circleOutlined(t.accent, t.text, 0.8f));
                LinearLayout.LayoutParams d1Lp = new LinearLayout.LayoutParams(dp(18), dp(18));
                d1Lp.setMarginEnd(dp(5));
                row.addView(dot1, d1Lp);

                View dot2 = new View(this);
                dot2.setBackground(circleOutlined(t.secondary, t.text, 0.8f));
                LinearLayout.LayoutParams d2Lp = new LinearLayout.LayoutParams(dp(14), dp(14));
                d2Lp.setMarginEnd(dp(10));
                row.addView(dot2, d2Lp);

                TextView nameTv = new TextView(this);
                nameTv.setText(t.name);
                nameTv.setTextColor(t.text);
                nameTv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.5f);
                nameTv.setTypeface(isCurrent ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
                row.addView(nameTv, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

                if (isCurrent) {
                    TextView chk = new TextView(this);
                    chk.setText("✓");
                    chk.setTextColor(t.accent);
                    chk.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
                    chk.setTypeface(Typeface.DEFAULT_BOLD);
                    row.addView(chk);
                }

                row.setOnClickListener(v -> {
                    if (dlgRef[0] != null) dlgRef[0].dismiss();
                    applyThemeLive(t);
                });

                LinearLayout.LayoutParams rLp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
                rLp.bottomMargin = dp(6);
                list.addView(row, rLp);
            }
        }
        scroll.addView(list);

        dlgRef[0] = new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Estilos (35 temas)")
            .setView(scroll)
            .setNegativeButton("Cerrar", null)
            .show();
    }

    private void showTrackActionDialog(int pos) {
        Models.Track t = previewTracks.get(pos);
        List<String> opts = new ArrayList<>();
        opts.add("▶ Abrir en Spotify");
        if (!reserveTracks.isEmpty()) opts.add("🔄 Cambiar por otra canción");
        opts.add("✕ Quitar de la lista");
        opts.add("🚫 Nunca más esta canción");
        if (!t.artists.isEmpty()) opts.add("🚫 Nunca más " + t.artists.get(0));
        opts.add("📋 Copiar nombre");

        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle(t.name)
            .setItems(opts.toArray(new String[0]), (d, which) -> {
                String picked = opts.get(which);
                if (picked.startsWith("▶")) openTrackInSpotify(t);
                else if (picked.startsWith("🔄")) {
                    dismissedIds.add(t.id);
                    Models.Track rep = reserveTracks.remove(0);
                    previewTracks.set(pos, rep);
                    refreshMyListUi("Cambiada por " + rep.name);
                } else if (picked.startsWith("✕")) {
                    dismissedIds.add(t.id);
                    previewTracks.remove(pos);
                    refreshMyListUi(previewTracks.size() + " canciones en Mi Lista");
                } else if (picked.contains("esta canción")) {
                    blacklist.addTrack(t.id);
                    previewTracks.remove(pos);
                    refreshMyListUi("Bloqueada para siempre.");
                    refreshAllState();
                } else if (picked.startsWith("🚫 Nunca más ")) {
                    String artist = t.artists.get(0);
                    blacklist.addArtist(artist);
                    previewTracks = blacklist.filterTracks(previewTracks);
                    refreshMyListUi("Artista bloqueado: " + artist);
                    refreshAllState();
                } else if (picked.startsWith("📋")) {
                    copyText(t.name + " — " + t.artistsDisplay());
                }
            })
            .show();
    }

    private void showTargetPlaylistPicker() {
        List<Models.Playlist> writable = new ArrayList<>();
        for (Models.Playlist pl : playlists) {
            if (!"__liked__".equals(pl.id) && !pl.restricted) writable.add(pl);
        }
        if (writable.isEmpty()) {
            showError("No hay playlists propias cargadas. Ve a Ajustes → Actualizar biblioteca.");
            return;
        }
        String[] names = new String[writable.size()];
        for (int i = 0; i < writable.size(); i++) {
            Models.Playlist pl = writable.get(i);
            names[i] = pl.name + " (" + pl.tracks.size() + ")";
        }
        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Elegir playlist destino")
            .setItems(names, (d, which) -> {
                Models.Playlist chosen = writable.get(which);
                targetPlaylistId = chosen.id;
                targetPlaylistName = chosen.name;
                targetPlBtn.setText("Destino: " + chosen.name + " ▾");
            })
            .show();
    }

    private void showFiltersDialog() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(18), dp(12), dp(18), dp(8));

        TextView expLbl = new TextView(this);
        expLbl.setText("Contenido explícito:");
        expLbl.setTextColor(theme.text);
        expLbl.setTypeface(Typeface.DEFAULT_BOLD);
        box.addView(expLbl);

        LinearLayout expRow = new LinearLayout(this);
        expRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams expLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        expLp.topMargin = dp(6);
        expLp.bottomMargin = dp(12);

        final Models.ExplicitMode[] chosenMode = {explicitMode};
        Button eAny = makePillButton("Indistinto", false);
        Button eNo = makePillButton("Sin explícitas", false);
        Button eOnly = makePillButton("Solo explícitas", false);
        Runnable refreshBtns = () -> {
            stylePillButton(eAny, chosenMode[0] == Models.ExplicitMode.ANY);
            stylePillButton(eNo, chosenMode[0] == Models.ExplicitMode.EXCLUDE);
            stylePillButton(eOnly, chosenMode[0] == Models.ExplicitMode.ALLOW_ONLY);
        };
        refreshBtns.run();
        eAny.setOnClickListener(v -> { chosenMode[0] = Models.ExplicitMode.ANY; refreshBtns.run(); });
        eNo.setOnClickListener(v -> { chosenMode[0] = Models.ExplicitMode.EXCLUDE; refreshBtns.run(); });
        eOnly.setOnClickListener(v -> { chosenMode[0] = Models.ExplicitMode.ALLOW_ONLY; refreshBtns.run(); });

        LinearLayout.LayoutParams p1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        p1.setMarginEnd(dp(4));
        expRow.addView(eAny, p1);
        LinearLayout.LayoutParams p2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        p2.setMarginEnd(dp(4));
        expRow.addView(eNo, p2);
        expRow.addView(eOnly, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        box.addView(expRow, expLp);

        TextView exLbl = new TextView(this);
        exLbl.setText("No repetir canciones de estas playlists:");
        exLbl.setTextColor(theme.text);
        exLbl.setTypeface(Typeface.DEFAULT_BOLD);
        box.addView(exLbl);

        final Set<String> tempExcl = new HashSet<>(excludedPlaylistIds);
        ScrollView plScroll = new ScrollView(this);
        LinearLayout plBox = new LinearLayout(this);
        plBox.setOrientation(LinearLayout.VERTICAL);
        for (Models.Playlist pl : playlists) {
            if (pl.tracks.isEmpty()) continue;
            CheckBox cb = new CheckBox(this);
            cb.setText(pl.name + " (" + pl.tracks.size() + ")");
            cb.setTextColor(theme.text);
            cb.setChecked(tempExcl.contains(pl.id));
            cb.setOnCheckedChangeListener((bv, isChecked) -> {
                if (isChecked) tempExcl.add(pl.id);
                else tempExcl.remove(pl.id);
            });
            plBox.addView(cb);
        }
        plScroll.addView(plBox);
        LinearLayout.LayoutParams scLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(200));
        scLp.topMargin = dp(6);
        box.addView(plScroll, scLp);

        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Filtros y exclusiones")
            .setView(box)
            .setPositiveButton("Guardar", (d, w) -> {
                excludedPlaylistIds.clear();
                excludedPlaylistIds.addAll(tempExcl);
                explicitMode = chosenMode[0];
                refreshAllState();
                toast("Filtros guardados");
            })
            .setNeutralButton("Limpiar", (d, w) -> {
                excludedPlaylistIds.clear();
                explicitMode = Models.ExplicitMode.ANY;
                refreshAllState();
            })
            .setNegativeButton("Cancelar", null)
            .show();
    }

    private void showBlacklistDialog() {
        List<String> items = new ArrayList<>();
        List<String> artists = blacklist.getArtists();
        List<String> tracks = blacklist.getTrackIds();
        for (String a : artists) items.add("Artista: " + a);
        for (String t : tracks) items.add("Canción: " + t);
        if (items.isEmpty()) {
            toast("Tu Lista Negra está vacía.");
            return;
        }
        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Lista Negra (toca para quitar)")
            .setItems(items.toArray(new String[0]), (d, which) -> {
                if (which < artists.size()) blacklist.removeArtist(artists.get(which));
                else blacklist.removeTrack(tracks.get(which - artists.size()));
                refreshAllState();
                toast("Quitado");
            })
            .setNeutralButton("Vaciar", (d, w) -> {
                blacklist.clear();
                refreshAllState();
            })
            .setNegativeButton("Cerrar", null)
            .show();
    }

    private void showConnectDialog() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(14), dp(20), dp(8));

        TextView info = new TextView(this);
        info.setText("Pega tu Spotify Client ID y autoriza tu cuenta (Redirect URI: " + SpotifyApi.REDIRECT_URI + "):");
        info.setTextColor(theme.text);
        info.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        box.addView(info);

        Button copyUriBtn = makeChip("Copiar Redirect URI");
        copyUriBtn.setOnClickListener(v -> copyText(SpotifyApi.REDIRECT_URI));
        LinearLayout.LayoutParams cuLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cuLp.topMargin = dp(8);
        cuLp.bottomMargin = dp(10);
        box.addView(copyUriBtn, cuLp);

        EditText clientInput = makePillInput("Spotify Client ID");
        clientInput.setText(api.getClientId());
        box.addView(clientInput, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        AlertDialog.Builder b = new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Cuenta Spotify")
            .setView(box)
            .setPositiveButton("Conectar", (d, w) -> {
                api.setClientId(clientInput.getText().toString());
                clearError();
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(api.buildAuthUrl())));
                } catch (Exception e) {
                    showError(safeMsg(e));
                }
            })
            .setNegativeButton("Cancelar", null);

        if (api.isConnected()) {
            b.setNeutralButton("Cerrar sesión", (d, w) -> {
                api.logout();
                refreshAllState();
                updateLibraryEmptyState();
                toast("Sesión cerrada");
            });
        }
        b.show();
    }

    // ── Zero-Config Automatic OTA Updates ────────────────────────────────────

    private void requestNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= 33) {
            if (checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, REQ_NOTIF_PERM);
            }
        }
    }

    private void updateBannerState() {
        boolean hasUpdate = availableUpdate != null && availableUpdate.updateAvailable;
        updateBanner.setVisibility(hasUpdate ? View.VISIBLE : View.GONE);
        if (hasUpdate) {
            String ver = availableUpdate.versionName.isEmpty()
                ? ("#" + availableUpdate.versionCode)
                : ("v" + availableUpdate.versionName);
            updateBannerText.setText("⬇ Nueva versión " + ver + " lista");
        }
        if (settingsUpdateBadge != null) {
            if (hasUpdate) {
                settingsUpdateBadge.setText("ACTUALIZAR");
                settingsUpdateBadge.setBackground(pillSolid(theme.accent, 10));
                settingsUpdateBadge.setTextColor(theme.accentFg);
            } else {
                settingsUpdateBadge.setText("v" + updater.getInstalledVersionName() + " · Al día");
                settingsUpdateBadge.setBackground(pillOutlined(theme.inputBg, theme.border, 10, 1.0f));
                settingsUpdateBadge.setTextColor(theme.muted);
            }
        }
    }

    private void checkUpdatesAsync(boolean silent) {
        if (!silent) {
            clearError();
            setBusy(true, "Buscando actualización…");
        }
        executor.execute(() -> {
            try {
                AppUpdater.ReleaseInfo info = updater.checkForUpdate();
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    if (!silent) setBusy(false, null);
                    availableUpdate = info;
                    updateBannerState();
                    if (info != null && info.updateAvailable) {
                        updater.maybeNotifyNewVersion(info);
                        if (!silent) {
                            String ver = "v" + info.versionName;
                            String body = info.notes.isEmpty() ? "Lista para descargar e instalar." : info.notes;
                            new AlertDialog.Builder(this, dialogThemeId())
                                .setTitle("Nueva versión " + ver)
                                .setMessage(body)
                                .setPositiveButton("Actualizar ahora", (d, w) -> downloadAndInstallUpdate(info))
                                .setNegativeButton("Después", null)
                                .show();
                        }
                    } else if (!silent) {
                        toast("Ya tienes la última versión (v" + updater.getInstalledVersionName() + ").");
                    }
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    if (!silent) {
                        setBusy(false, null);
                        refreshAllState();
                        showError("No se pudo revisar actualizaciones: " + safeMsg(e));
                    }
                });
            }
        });
    }

    private void downloadAndInstallUpdate(AppUpdater.ReleaseInfo info) {
        clearError();
        setBusy(true, "Descargando actualización…");
        executor.execute(() -> {
            try {
                updater.downloadApk(info.apkUrl, (pct, done, total) ->
                    runOnUiThread(() -> {
                        if (!isFinishing() && !isDestroyed()) {
                            headerSub.setText("Descargando actualización: " + pct + "%…");
                        }
                    })
                );
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    if (!getPackageManager().canRequestPackageInstalls()) {
                        pendingInstallAfterPermission = true;
                        new AlertDialog.Builder(this, dialogThemeId())
                            .setTitle("Permiso para actualizar")
                            .setMessage("Activa \"Permitir desde esta fuente\" y al regresar se actualizará automáticamente.")
                            .setPositiveButton("Abrir ajustes", (d, w) -> {
                                Intent i = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                    Uri.parse("package:" + getPackageName()));
                                startActivity(i);
                            })
                            .setNegativeButton("Cancelar", (d, w) -> pendingInstallAfterPermission = false)
                            .show();
                    } else {
                        updater.launchInstaller(this);
                    }
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    showError("Error descargando actualización: " + safeMsg(e));
                });
            }
        });
    }

    // ── Sync Playlists ───────────────────────────────────────────────────────

    private void syncPlaylists() {
        if (!requireConnected()) return;
        clearError();
        setBusy(true, "Leyendo tus playlists de Spotify…");
        executor.execute(() -> {
            try {
                Models.SyncResult sync = api.fetchAllPlaylists((cur, total, name) ->
                    runOnUiThread(() -> {
                        if (isFinishing() || isDestroyed()) return;
                        headerSub.setText(total > 0 ? ("Leyendo " + cur + "/" + total + ": " + name) : ("Leyendo " + name));
                    })
                );
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    playlists = sync.playlists;
                    setBusy(false, null);
                    refreshAllState();
                    showPlaylistsOverview();
                    toast("Listo: " + playlists.size() + " playlists · " + LibraryQA.totalTrackCount(playlists) + " canciones");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    showError("Error leyendo playlists: " + safeMsg(e));
                });
            }
        });
    }

    // ── State Refresh Helpers ────────────────────────────────────────────────

    private void refreshAllState() {
        String user = api.getDisplayName();
        int plCnt = playlists.size();
        int trCnt = LibraryQA.totalTrackCount(playlists);
        int artCnt = LibraryQA.uniqueArtistCount(playlists);

        refreshMoodCardsUi();
        refreshArtistAvatarsUi();
        refreshCountPillsUi();

        if (statPlsNum != null) statPlsNum.setText(String.valueOf(plCnt));
        if (statTracksNum != null) statTracksNum.setText(String.valueOf(trCnt));
        if (statArtistsNum != null) statArtistsNum.setText(String.valueOf(artCnt));
        if (barChartView != null) {
            barChartView.setTheme(theme);
            barChartView.setPlaylists(playlists);
        }

        String top = LibraryQA.topArtist(playlists);
        if (libChipTopArtist != null) libChipTopArtist.setText(top != null ? top : "Top Artista");

        // Settings rows
        if (settingsAvatar != null) {
            settingsAvatar.setText(api.isConnected() && !user.isEmpty() ? initialsOf(user) : "👤");
            settingsUserName.setText(api.isConnected() && !user.isEmpty() ? user : "Invitado");
            settingsUserSub.setText(api.isConnected() ? "Conectado a Spotify" : "Toca para conectar Spotify");
            settingsThemeVal.setText(theme.name + "  ›");
            settingsSyncVal.setText(plCnt + " playlists  ›");
            String expLabel = explicitMode == Models.ExplicitMode.EXCLUDE ? "Sin explícitas"
                : (explicitMode == Models.ExplicitMode.ALLOW_ONLY ? "Solo explícitas" : "Indistinto");
            settingsExplicitVal.setText(expLabel + "  ›");
            settingsExcludedVal.setText(excludedPlaylistIds.size() + " activas  ›");
            settingsBlacklistVal.setText(blacklist.totalCount() + " bloqueadas  ›");
            settingsAccountVal.setText((api.isConnected() ? "Conectado" : "Conectar") + "  ›");
        }
        updateBannerState();

        if (combineAdapter != null) {
            combineAdapter.refresh();
            boolean noCombine = combineAdapter.getCount() == 0;
            combineListView.setVisibility(noCombine ? View.GONE : View.VISIBLE);
            combineEmptyView.setVisibility(noCombine ? View.VISIBLE : View.GONE);
        }
        updateCombineCtaLabel();
        refreshMyListUi(null);
    }

    private void refreshMyListUi(String subtitle) {
        if (subtitle != null) lastMyListSub = subtitle;
        myListSub.setText(lastMyListSub);
        dockLabels[TAB_MYLIST].setText(previewTracks.isEmpty() ? "MI LISTA" : ("LISTA (" + previewTracks.size() + ")"));
        myListAdapter.notifyDataSetChanged();
        boolean empty = previewTracks.isEmpty();
        myListView.setVisibility(empty ? View.GONE : View.VISIBLE);
        myListEmptyView.setVisibility(empty ? View.VISIBLE : View.GONE);
    }

    private void updateLibraryEmptyState() {
        boolean hasRows = libraryAdapter != null && libraryAdapter.getCount() > 0;
        libraryList.setVisibility(hasRows ? View.VISIBLE : View.GONE);
        libraryEmptyView.setVisibility(hasRows ? View.GONE : View.VISIBLE);
        if (!hasRows) {
            if (!api.isConnected()) libraryEmptyView.setText("Conecta Spotify en la pestaña Ajustes.");
            else if (playlists.isEmpty()) libraryEmptyView.setText("Ve a Ajustes → Actualizar biblioteca.");
            else libraryEmptyView.setText("Sin resultados.\nToca \"Playlists\" para volver.");
        }
    }

    private boolean requireConnected() {
        if (!api.isConnected()) {
            showConnectDialog();
            return false;
        }
        return true;
    }

    private Models.Playlist findPlaylistByIdOrName(String id, String name) {
        for (Models.Playlist pl : playlists) {
            if (id != null && !id.isEmpty() && id.equals(pl.id)) return pl;
        }
        for (Models.Playlist pl : playlists) {
            if (name != null && name.equals(pl.name)) return pl;
        }
        return null;
    }

    private void openTrackInSpotify(Models.Track track) {
        if (track == null) return;
        if (!track.uri.isEmpty()) {
            try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(track.uri))); return; }
            catch (ActivityNotFoundException ignored) {}
        }
        if (!track.id.isEmpty()) {
            try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://open.spotify.com/track/" + track.id))); return; }
            catch (ActivityNotFoundException ignored) {}
        }
        copyText(track.name + " — " + track.artistsDisplay());
    }

    private void copyLibraryResult() {
        if (lastLibraryResult != null) copyText(lastLibraryResult.copyableText());
    }

    private void copyTrackList(List<Models.Track> tracks) {
        if (tracks == null || tracks.isEmpty()) return;
        StringBuilder sb = new StringBuilder();
        for (Models.Track t : tracks) {
            if (sb.length() > 0) sb.append('\n');
            sb.append(t.name).append(" — ").append(t.artistsDisplay());
        }
        copyText(sb.toString());
    }

    private void copyText(String text) {
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("Ode Playlists", text));
            toast("Copiado");
        }
    }

    private void setBusy(boolean isBusy, String msg) {
        this.busy = isBusy;
        progressBar.setVisibility(isBusy ? View.VISIBLE : View.GONE);
        if (createCtaBtn != null) createCtaBtn.setEnabled(!isBusy);
        if (combineCtaBtn != null) combineCtaBtn.setEnabled(!isBusy);
        if (exportCtaBtn != null) exportCtaBtn.setEnabled(!isBusy);
        if (msg != null) headerSub.setText(msg);
        else headerSub.setText(HEADER_SUBS[currentTab]);
    }

    private void showError(String msg) {
        errorText.setText(msg);
        errorBanner.setVisibility(View.VISIBLE);
    }

    private void clearError() {
        errorBanner.setVisibility(View.GONE);
        errorText.setText("");
    }

    private void hideKeyboard() {
        View focus = getCurrentFocus();
        if (focus != null) {
            InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
            if (imm != null) imm.hideSoftInputFromWindow(focus.getWindowToken(), 0);
        }
    }

    private String safeMsg(Throwable t) {
        String m = t == null ? null : t.getMessage();
        return (m == null || m.trim().isEmpty()) ? (t == null ? "Error desconocido" : t.getClass().getSimpleName()) : m;
    }

    private void toast(String msg) {
        Toast.makeText(this, msg, Toast.LENGTH_LONG).show();
    }

    // ── Styled Component Builders ────────────────────────────────────────────

    private TextView makeStepLabel(String text) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setTextColor(theme.muted);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        tv.setTypeface(Typeface.DEFAULT_BOLD);
        tv.setLetterSpacing(0.08f);
        return tv;
    }

    private LinearLayout wrapDialogView(View child) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(12), dp(20), dp(8));
        box.addView(child, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return box;
    }

    private EditText makePillInput(String hint) {
        EditText et = new EditText(this);
        et.setHint(hint);
        et.setHintTextColor(theme.muted);
        et.setTextColor(theme.text);
        et.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.5f);
        et.setSingleLine(true);
        et.setBackground(pillOutlined(theme.inputBg, theme.border, 16, 1.0f));
        et.setPadding(dp(14), dp(10), dp(14), dp(10));
        return et;
    }

    private Button makeGiantPillCta(String text) {
        Button b = new Button(this);
        b.setText(text);
        b.setAllCaps(true);
        b.setLetterSpacing(0.08f);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.5f);
        b.setTextColor(theme.accentFg);
        b.setBackground(pillSolid(theme.accent, 24));
        b.setPadding(dp(20), dp(13), dp(20), dp(13));
        b.setMinHeight(0);
        b.setMinimumHeight(dp(48));
        return b;
    }

    private Button makePillButton(String text, boolean solidAccent) {
        Button b = new Button(this);
        b.setText(text);
        b.setAllCaps(false);
        b.setSingleLine(true);
        b.setEllipsize(TextUtils.TruncateAt.END);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        b.setPadding(dp(10), dp(7), dp(10), dp(7));
        b.setMinHeight(0);
        b.setMinimumHeight(dp(36));
        stylePillButton(b, solidAccent);
        return b;
    }

    private void stylePillButton(Button b, boolean solidAccent) {
        if (solidAccent) {
            b.setBackground(pillSolid(theme.accent, 18));
            b.setTextColor(theme.accentFg);
        } else {
            b.setBackground(pillOutlined(theme.card, theme.border, 18, 1.1f));
            b.setTextColor(theme.text);
        }
    }

    private Button makeChip(String text) {
        Button b = new Button(this);
        b.setText(text);
        b.setAllCaps(false);
        b.setSingleLine(true);
        b.setTextColor(theme.text);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        b.setBackground(pillOutlined(theme.card, theme.border, 18, 1.0f));
        b.setPadding(dp(12), dp(5), dp(12), dp(5));
        b.setMinHeight(0);
        b.setMinimumHeight(dp(32));
        return b;
    }

    private void addChip(LinearLayout parent, Button chip) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMarginEnd(dp(6));
        parent.addView(chip, lp);
    }

    private GradientDrawable roundedBottom(int color, int radiusDp) {
        float r = dp(radiusDp);
        GradientDrawable gd = new GradientDrawable();
        gd.setColor(color);
        gd.setCornerRadii(new float[]{0, 0, 0, 0, r, r, r, r});
        return gd;
    }

    private GradientDrawable pillSolid(int color, int radiusDp) {
        GradientDrawable gd = new GradientDrawable();
        gd.setColor(color);
        gd.setCornerRadius(dp(radiusDp));
        return gd;
    }

    private GradientDrawable pillOutlined(int fill, int stroke, int radiusDp, float strokeDp) {
        GradientDrawable gd = new GradientDrawable();
        gd.setColor(fill);
        gd.setStroke(Math.max(1, Math.round(strokeDp * getResources().getDisplayMetrics().density)), stroke);
        gd.setCornerRadius(dp(radiusDp));
        return gd;
    }

    private GradientDrawable circleOutlined(int fill, int stroke, float strokeDp) {
        GradientDrawable gd = new GradientDrawable();
        gd.setShape(GradientDrawable.OVAL);
        gd.setColor(fill);
        gd.setStroke(Math.max(1, Math.round(strokeDp * getResources().getDisplayMetrics().density)), stroke);
        return gd;
    }

    private static int withAlpha(int color, int alpha) {
        return Color.argb(alpha, Color.red(color), Color.green(color), Color.blue(color));
    }

    private int dp(int v) {
        return Math.round(TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    // ── Clean Adapters (Image 2 & Image 3 Typography) ────────────────────────

    private final class CombineAdapter extends BaseAdapter {
        private List<Models.Playlist> visible = new ArrayList<>();

        void refresh() {
            List<Models.Playlist> next = new ArrayList<>();
            for (Models.Playlist pl : playlists) {
                if (!pl.tracks.isEmpty()) next.add(pl);
            }
            visible = next;
            notifyDataSetChanged();
        }

        @Override public int getCount() { return visible.size(); }
        @Override public Models.Playlist getItem(int pos) { return pos >= 0 && pos < visible.size() ? visible.get(pos) : null; }
        @Override public long getItemId(int pos) { return pos; }

        @Override
        public View getView(int pos, View convertView, ViewGroup parent) {
            LinearLayout row;
            TextView title;
            TextView count;
            if (convertView == null) {
                row = new LinearLayout(MainActivity.this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                row.setGravity(Gravity.CENTER_VERTICAL);
                row.setPadding(dp(16), dp(13), dp(16), dp(13));

                title = new TextView(MainActivity.this);
                title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
                title.setTypeface(Typeface.DEFAULT_BOLD);
                title.setSingleLine(true);
                title.setEllipsize(TextUtils.TruncateAt.END);
                row.addView(title, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

                count = new TextView(MainActivity.this);
                count.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
                count.setTypeface(Typeface.DEFAULT_BOLD);
                count.setPadding(dp(8), 0, 0, 0);
                row.addView(count);

                row.setTag(new TextView[]{title, count});
            } else {
                row = (LinearLayout) convertView;
                TextView[] refs = (TextView[]) row.getTag();
                title = refs[0];
                count = refs[1];
            }
            Models.Playlist pl = visible.get(pos);
            boolean sel = selectedCombineIds.contains(pl.id);
            row.setBackground(sel
                ? pillSolid(theme.accent, 16)
                : pillOutlined(theme.card, theme.border, 16, 1.1f));
            title.setText(pl.name);
            title.setTextColor(sel ? theme.accentFg : theme.text);
            count.setText((sel ? "✓  " : "") + pl.tracks.size());
            count.setTextColor(sel ? theme.accentFg : theme.muted);
            return row;
        }
    }

    private static final class SimpleRowHolder {
        final TextView title;
        final TextView subtitle;
        final TextView right;
        SimpleRowHolder(TextView title, TextView subtitle, TextView right) {
            this.title = title;
            this.subtitle = subtitle;
            this.right = right;
        }
    }

    private LinearLayout createHairlineRowView() {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(4), dp(12), dp(4), dp(12));

        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);

        TextView t1 = new TextView(this);
        t1.setTextColor(theme.text);
        t1.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        t1.setTypeface(Typeface.DEFAULT_BOLD);
        t1.setSingleLine(true);
        t1.setEllipsize(TextUtils.TruncateAt.END);
        col.addView(t1);

        TextView t2 = new TextView(this);
        t2.setTextColor(theme.muted);
        t2.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        t2.setSingleLine(true);
        t2.setEllipsize(TextUtils.TruncateAt.END);
        col.addView(t2);

        TextView tr = new TextView(this);
        tr.setTextColor(theme.muted);
        tr.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        tr.setTypeface(Typeface.DEFAULT_BOLD);
        tr.setPadding(dp(10), 0, 0, 0);

        row.addView(col, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        row.addView(tr);
        row.setTag(new SimpleRowHolder(t1, t2, tr));
        return row;
    }

    private final class TrackListAdapter extends BaseAdapter {
        @Override public int getCount() { return previewTracks.size(); }
        @Override public Models.Track getItem(int pos) { return previewTracks.get(pos); }
        @Override public long getItemId(int pos) { return pos; }

        @Override
        public View getView(int pos, View convertView, ViewGroup parent) {
            LinearLayout row = (convertView == null) ? createHairlineRowView() : (LinearLayout) convertView;
            SimpleRowHolder h = (SimpleRowHolder) row.getTag();
            Models.Track t = previewTracks.get(pos);
            h.title.setText(t.name + (t.explicit ? " [E]" : ""));
            h.subtitle.setText(t.artistsDisplay());
            h.subtitle.setVisibility(View.VISIBLE);
            h.right.setText(t.durationDisplay() + "  ›");
            return row;
        }
    }

    private static final class LibRow {
        final String title;
        final String sub;
        final String right;
        LibRow(String title, String sub, String right) {
            this.title = title;
            this.sub = sub;
            this.right = right;
        }
    }

    private final class LibraryAdapter extends BaseAdapter {
        private List<LibRow> rows = Collections.emptyList();

        void setResult(Models.QueryResult res) {
            List<LibRow> next = new ArrayList<>();
            if (!res.matches.isEmpty()) {
                for (Models.TrackMatch m : res.matches) {
                    next.add(new LibRow(m.track.name, m.track.artistsDisplay(), m.track.durationDisplay()));
                }
            } else if (!res.artists.isEmpty()) {
                for (Models.ArtistCount a : res.artists) {
                    next.add(new LibRow(a.artist, "", a.trackCount + " canciones ›"));
                }
            } else if (!res.playlists.isEmpty()) {
                for (Models.PlaylistCount p : res.playlists) {
                    String right = (p.restricted && p.trackCount == 0)
                        ? "Restringida"
                        : (p.trackCount + " canciones ›");
                    next.add(new LibRow(p.name, "", right));
                }
            }
            rows = next;
            notifyDataSetChanged();
        }

        @Override public int getCount() { return rows.size(); }
        @Override public Object getItem(int pos) { return rows.get(pos); }
        @Override public long getItemId(int pos) { return pos; }

        @Override
        public View getView(int pos, View convertView, ViewGroup parent) {
            LinearLayout row = (convertView == null) ? createHairlineRowView() : (LinearLayout) convertView;
            SimpleRowHolder h = (SimpleRowHolder) row.getTag();
            LibRow item = rows.get(pos);
            h.title.setText(item.title);
            if (item.sub == null || item.sub.isEmpty()) {
                h.subtitle.setVisibility(View.GONE);
            } else {
                h.subtitle.setText(item.sub);
                h.subtitle.setVisibility(View.VISIBLE);
            }
            h.right.setText(item.right);
            return row;
        }
    }
}
