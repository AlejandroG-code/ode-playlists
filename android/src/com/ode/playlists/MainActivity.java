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
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private static final int REQ_NOTIF_PERM = 5001;

    private static final int TAB_DISCOVER = 0;
    private static final int TAB_COMBINE = 1;
    private static final int TAB_PASTE = 2;
    private static final int TAB_MYLIST = 3;
    private static final int TAB_LIBRARY = 4;

    private static final String[] TAB_PILL_TITLES = {
        "DESCUBRIR",
        "COMBINAR",
        "PEGAR LISTA",
        "MI LISTA",
        "BIBLIOTECA"
    };

    private SpotifyApi api;
    private AppUpdater updater;
    private PlaylistEngine.BlacklistStore blacklist;
    private UiThemes.Theme theme;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();

    // Persistent / session state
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
    private int currentTab = TAB_DISCOVER;
    private int discoverCount = 30;
    private String lastSeedText = "";
    private String lastPasteText = "";
    private String lastExportName = "";
    private String lastMyListSub = "Genera, combina, pega o envía canciones desde Biblioteca.";

    // Combine state
    private final Set<String> selectedCombineIds = new LinkedHashSet<>();
    private String combineOp = "union";
    private String combineSearchFilter = "";
    private int combineMaxCount = 100;
    private boolean combineShuffle = false;
    private boolean combineInterleave = true;

    // Export state
    private String exportMode = "create";
    private String targetPlaylistId = "";
    private String targetPlaylistName = "";

    // Top bar & chrome views
    private LinearLayout topContainer;
    private LinearLayout bottomDock;
    private Button avatarBtn;
    private Button centerPillBtn;
    private Button menuBtn;
    private TextView statusLabel;
    private ProgressBar progressBar;
    private LinearLayout updateBanner;
    private TextView updateBannerText;
    private LinearLayout errorBanner;
    private TextView errorText;
    private final View[] pages = new View[5];
    private final LinearLayout[] dockTiles = new LinearLayout[5];
    private final TextView[] dockIcons = new TextView[5];
    private final TextView[] dockLabels = new TextView[5];

    // Page 0: Discover (Bento Grid + Segmented Summary Bars)
    private EditText seedInput;
    private TextView tileCountTitle;
    private TextView tileFiltersSub;
    private LinearLayout tileGenerate;
    private LinearLayout tileDeepCuts;
    private LinearLayout tileRadar;
    private LinearLayout tileRandom;
    private TextView barPlsVal;
    private TextView barTracksVal;
    private TextView barArtistsVal;
    private TextView barFiltersVal;

    // Page 1: Combine
    private EditText combineSearchInput;
    private ListView combineListView;
    private CombineAdapter combineAdapter;
    private Button opUnionBtn;
    private Button opInterBtn;
    private Button opDiffBtn;
    private EditText combineMaxInput;
    private CheckBox combineShuffleChk;
    private CheckBox combineInterleaveChk;
    private Button combineGoBtn;

    // Page 2: Paste
    private EditText pasteEditor;
    private Button resolveBtn;

    // Page 3: My List
    private TextView myListTitle;
    private TextView myListSub;
    private ListView myListView;
    private TextView myListEmptyView;
    private TrackListAdapter myListAdapter;
    private Button modeCreateBtn;
    private Button modeAppendBtn;
    private Button modeSyncBtn;
    private EditText exportNameInput;
    private Button targetPlBtn;
    private CheckBox dryRunChk;
    private Button exportBtn;

    // Page 4: Library
    private TextView ringPlsNum;
    private TextView ringTracksNum;
    private TextView ringArtistsNum;
    private EditText queryInput;
    private Button chipArtist;
    private TextView summaryLabel;
    private Button sendToMyListBtn;
    private Button copyBtn;
    private ListView libraryList;
    private TextView libraryEmptyView;
    private LibraryAdapter libraryAdapter;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        theme = UiThemes.loadSaved(this);
        configureSystemBars();

        api = new SpotifyApi(this);
        updater = new AppUpdater(this);
        blacklist = new PlaylistEngine.BlacklistStore(this);
        playlists = api.loadCache();

        buildUi();
        refreshAllState();

        if (!playlists.isEmpty()) {
            showPlaylistsOverview();
        } else {
            updateLibraryEmptyState();
        }
        selectTab(TAB_DISCOVER);
        handleIntent(getIntent());

        if (!updater.getUpdateSource().isEmpty()) {
            AppUpdater.scheduleBackgroundChecks(this);
            if (updater.shouldAutoCheckOnLaunch()) {
                checkUpdatesAsync(true);
            }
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
        executor.shutdownNow();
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

    private void configureSystemBars() {
        getWindow().setStatusBarColor(theme.bg);
        getWindow().setNavigationBarColor(theme.sidebar);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            View decor = getWindow().getDecorView();
            decor.post(() -> {
                if (isFinishing() || isDestroyed()) return;
                WindowInsetsController ctrl = decor.getWindowInsetsController();
                if (ctrl != null) {
                    int lightFlags = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                        | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                    ctrl.setSystemBarsAppearance(theme.isLight ? lightFlags : 0, lightFlags);
                }
            });
        } else {
            @SuppressWarnings("deprecation")
            int flags = theme.isLight ? View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR : 0;
            getWindow().getDecorView().setSystemUiVisibility(flags);
        }
    }

    private int dialogThemeId() {
        return theme.isLight
            ? android.R.style.Theme_Material_Light_Dialog_Alert
            : android.R.style.Theme_Material_Dialog_Alert;
    }

    private void applyThemeLive(UiThemes.Theme next) {
        // Save current text inputs before rebuilding views
        if (seedInput != null) lastSeedText = seedInput.getText().toString();
        if (pasteEditor != null) lastPasteText = pasteEditor.getText().toString();
        if (exportNameInput != null) lastExportName = exportNameInput.getText().toString();
        if (combineMaxInput != null) combineMaxCount = readTargetCount(combineMaxInput, combineMaxCount);
        if (combineShuffleChk != null) combineShuffle = combineShuffleChk.isChecked();
        if (combineInterleaveChk != null) combineInterleave = combineInterleaveChk.isChecked();

        UiThemes.save(this, next.name);
        this.theme = next;
        configureSystemBars();
        buildUi();
        refreshAllState();
        if (lastLibraryResult != null) {
            applyLibraryResult(lastLibraryResult);
        } else if (!playlists.isEmpty()) {
            showPlaylistsOverview();
        } else {
            updateLibraryEmptyState();
        }
        updateBannerState();
        selectTab(currentTab);
        toast("Tema: " + next.name);
    }

    // ── OAuth Callback Handling ──────────────────────────────────────────────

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
            showError("El enlace de retorno no contiene un código de autorización válido.");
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
                    showError("Error al conectar con Spotify: " + safeMsg(e));
                });
            }
        });
    }

    // ── Minimal Reference-Image-1 Shell ──────────────────────────────────────

    private void buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(theme.bg);

        topContainer = new LinearLayout(this);
        topContainer.setOrientation(LinearLayout.VERTICAL);
        topContainer.setPadding(dp(16), dp(10), dp(16), dp(6));

        // Top Minimal Navigation Row: [Circular Avatar]  [SOLID CENTER PILL]  [☰ Menu]
        LinearLayout topRow = new LinearLayout(this);
        topRow.setOrientation(LinearLayout.HORIZONTAL);
        topRow.setGravity(Gravity.CENTER_VERTICAL);

        avatarBtn = new Button(this);
        avatarBtn.setAllCaps(true);
        avatarBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        avatarBtn.setTypeface(Typeface.DEFAULT_BOLD);
        avatarBtn.setTextColor(theme.text);
        avatarBtn.setBackground(circleOutlined(theme.card, theme.text, 1.5f));
        avatarBtn.setPadding(0, 0, 0, 0);
        avatarBtn.setMinWidth(0);
        avatarBtn.setMinHeight(0);
        avatarBtn.setOnClickListener(v -> showConnectDialog());
        topRow.addView(avatarBtn, new LinearLayout.LayoutParams(dp(38), dp(38)));

        FrameLayout centerWrap = new FrameLayout(this);
        centerPillBtn = new Button(this);
        centerPillBtn.setText(TAB_PILL_TITLES[currentTab]);
        centerPillBtn.setAllCaps(true);
        centerPillBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        centerPillBtn.setTypeface(Typeface.DEFAULT_BOLD);
        centerPillBtn.setLetterSpacing(0.10f);
        centerPillBtn.setTextColor(theme.accentFg);
        centerPillBtn.setBackground(pillSolid(theme.accent, 20));
        centerPillBtn.setPadding(dp(22), dp(6), dp(22), dp(6));
        centerPillBtn.setMinHeight(0);
        centerPillBtn.setMinimumHeight(dp(34));
        centerPillBtn.setOnClickListener(v -> showThemePickerDialog());
        centerWrap.addView(centerPillBtn, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER));
        topRow.addView(centerWrap, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        menuBtn = new Button(this);
        menuBtn.setText("☰");
        menuBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        menuBtn.setTextColor(theme.text);
        menuBtn.setBackgroundColor(Color.TRANSPARENT);
        menuBtn.setPadding(0, 0, 0, 0);
        menuBtn.setMinWidth(0);
        menuBtn.setMinHeight(0);
        menuBtn.setOnClickListener(v -> showMainMenuDialog());
        topRow.addView(menuBtn, new LinearLayout.LayoutParams(dp(38), dp(38)));

        topContainer.addView(topRow, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Subtle centered date/status caption (like "Monday, 21 September" in Reference Image 1)
        statusLabel = new TextView(this);
        statusLabel.setGravity(Gravity.CENTER);
        statusLabel.setTextColor(theme.muted);
        statusLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        statusLabel.setPadding(0, dp(6), 0, dp(2));
        topContainer.addView(statusLabel, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        progressBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progressBar.setIndeterminate(true);
        progressBar.setVisibility(View.GONE);
        LinearLayout.LayoutParams progLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(4));
        progLp.topMargin = dp(2);
        topContainer.addView(progressBar, progLp);

        // Update Available Banner
        updateBanner = new LinearLayout(this);
        updateBanner.setOrientation(LinearLayout.HORIZONTAL);
        updateBanner.setGravity(Gravity.CENTER_VERTICAL);
        updateBanner.setBackground(pillOutlined(theme.accentSoftBg, theme.accent, 14, 1.2f));
        updateBanner.setPadding(dp(12), dp(8), dp(10), dp(8));
        updateBanner.setVisibility(View.GONE);

        updateBannerText = new TextView(this);
        updateBannerText.setTextColor(theme.text);
        updateBannerText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        updateBannerText.setTypeface(Typeface.DEFAULT_BOLD);

        Button bannerInstallBtn = makePillButton("Actualizar", true);
        bannerInstallBtn.setOnClickListener(v -> showUpdateDialog());

        LinearLayout.LayoutParams ubTxtLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        ubTxtLp.setMarginEnd(dp(8));
        updateBanner.addView(updateBannerText, ubTxtLp);
        updateBanner.addView(bannerInstallBtn, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        LinearLayout.LayoutParams ubLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        ubLp.topMargin = dp(6);
        topContainer.addView(updateBanner, ubLp);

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
        errLp.topMargin = dp(6);
        topContainer.addView(errorBanner, errLp);

        root.addView(topContainer, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // 5-Page Content Stack
        FrameLayout stack = new FrameLayout(this);
        pages[TAB_DISCOVER] = buildDiscoverPage();
        pages[TAB_COMBINE] = buildCombinePage();
        pages[TAB_PASTE] = buildPastePage();
        pages[TAB_MYLIST] = buildMyListPage();
        pages[TAB_LIBRARY] = buildLibraryPage();

        for (View p : pages) {
            p.setVisibility(View.GONE);
            stack.addView(p, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        }
        root.addView(stack, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // Floating Rounded-Square Bottom Dock (EXACT Reference Image 1 Signature!)
        View dockDivider = new View(this);
        dockDivider.setBackgroundColor(theme.border);
        root.addView(dockDivider, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));

        bottomDock = new LinearLayout(this);
        bottomDock.setOrientation(LinearLayout.HORIZONTAL);
        bottomDock.setBackgroundColor(theme.sidebar);
        bottomDock.setPadding(dp(10), dp(8), dp(10), dp(10));

        String[] icons = {"✦", "⇄", "▤", "♪", "◎"};
        String[] labels = {"DESCUBRIR", "COMBINAR", "PEGAR", "LISTA", "BIBLIO"};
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

        // Edge-to-edge safe insets (Android 8–15)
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
            topContainer.setPadding(dp(16) + left, dp(10) + top, dp(16) + right, dp(6));
            bottomDock.setPadding(dp(10) + left, dp(8), dp(10) + right, dp(10) + bottom);
            return insets;
        });

        setContentView(root);
        root.requestApplyInsets();
    }

    private void selectTab(int idx) {
        currentTab = idx;
        hideKeyboard();
        centerPillBtn.setText(TAB_PILL_TITLES[idx]);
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

    // ── Page 0: DESCUBRIR (Reference Image 1 Bento 3x2 + Segmented Bars) ─────

    private View buildDiscoverPage() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(16), dp(6), dp(16), dp(16));

        seedInput = makePillInput("Artista, canción o vibra (vacío = Random)…");
        seedInput.setText(lastSeedText);
        seedInput.setImeOptions(EditorInfo.IME_ACTION_DONE);
        seedInput.setOnEditorActionListener((v, actionId, event) -> {
            hideKeyboard();
            onDiscoverGenerate(false);
            return true;
        });
        page.addView(seedInput, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // 3x2 Bento Rounded-Square Grid (exact Reference Image 1 Screen 2!)
        LinearLayout row1 = new LinearLayout(this);
        row1.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams r1Lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        r1Lp.topMargin = dp(14);

        tileDeepCuts = makeBentoTile("Deep Cuts", "Discografía", false);
        tileDeepCuts.setOnClickListener(v -> onDeepCutsClicked());

        tileRadar = makeBentoTile("Estrenos", "Últimos 90d", false);
        tileRadar.setOnClickListener(v -> onRadarClicked());

        tileRandom = makeBentoTile("Random", "Al azar", false);
        tileRandom.setOnClickListener(v -> onDiscoverGenerate(true));

        addBentoToRow(row1, tileDeepCuts, true);
        addBentoToRow(row1, tileRadar, true);
        addBentoToRow(row1, tileRandom, false);
        page.addView(row1, r1Lp);

        LinearLayout row2 = new LinearLayout(this);
        row2.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams r2Lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        r2Lp.topMargin = dp(10);

        LinearLayout tileCount = makeBentoTile(discoverCount + "", "Canciones", false);
        tileCountTitle = (TextView) tileCount.getChildAt(0);
        tileCount.setOnClickListener(v -> showCountPickerDialog());

        LinearLayout tileFilters = makeBentoTile("Filtros", "0 activos", false);
        tileFiltersSub = (TextView) tileFilters.getChildAt(1);
        tileFilters.setOnClickListener(v -> showFiltersDialog());

        // Iconic solid accent "+" square tile from Reference Image 1!
        tileGenerate = makeBentoTile("+", "Generar", true);
        ((TextView) tileGenerate.getChildAt(0)).setTextSize(TypedValue.COMPLEX_UNIT_SP, 26);
        tileGenerate.setOnClickListener(v -> onDiscoverGenerate(false));

        addBentoToRow(row2, tileCount, true);
        addBentoToRow(row2, tileFilters, true);
        addBentoToRow(row2, tileGenerate, false);
        page.addView(row2, r2Lp);

        // "Resumen" segmented horizontal bar section (like "This week" in Reference Image 1!)
        TextView secHdr = new TextView(this);
        secHdr.setText("Tu biblioteca");
        secHdr.setTextColor(theme.text);
        secHdr.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        secHdr.setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout.LayoutParams secLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        secLp.topMargin = dp(20);
        secLp.bottomMargin = dp(8);
        page.addView(secHdr, secLp);

        View sep = new View(this);
        sep.setBackgroundColor(theme.border);
        page.addView(sep, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));

        barPlsVal = addSegmentedMetricRow(page, "Playlists", 4, 6);
        barTracksVal = addSegmentedMetricRow(page, "Canciones", 5, 6);
        barArtistsVal = addSegmentedMetricRow(page, "Artistas", 3, 6);
        barFiltersVal = addSegmentedMetricRow(page, "Tema activo", 6, 6);

        // Quick action pill to sync or switch theme
        LinearLayout footRow = new LinearLayout(this);
        footRow.setOrientation(LinearLayout.HORIZONTAL);
        footRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams fLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        fLp.topMargin = dp(16);

        Button syncPill = makePillButton("🔄 Leer playlists", false);
        syncPill.setOnClickListener(v -> syncPlaylists());
        Button themePill = makePillButton("🎨 Cambiar tema", false);
        themePill.setOnClickListener(v -> showThemePickerDialog());

        LinearLayout.LayoutParams sp1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        sp1.setMarginEnd(dp(8));
        footRow.addView(syncPill, sp1);
        footRow.addView(themePill, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        page.addView(footRow, fLp);

        scroll.addView(page);
        return scroll;
    }

    private LinearLayout makeBentoTile(String main, String sub, boolean solidAccent) {
        LinearLayout tile = new LinearLayout(this);
        tile.setOrientation(LinearLayout.VERTICAL);
        tile.setGravity(Gravity.CENTER);
        tile.setPadding(dp(8), dp(14), dp(8), dp(14));
        tile.setMinimumHeight(dp(88));
        tile.setBackground(solidAccent
            ? pillSolid(theme.accent, 20)
            : pillOutlined(theme.card, theme.border, 20, 1.2f));

        TextView t1 = new TextView(this);
        t1.setText(main);
        t1.setGravity(Gravity.CENTER);
        t1.setTextColor(solidAccent ? theme.accentFg : theme.text);
        t1.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        t1.setTypeface(Typeface.DEFAULT_BOLD);
        tile.addView(t1);

        TextView t2 = new TextView(this);
        t2.setText(sub);
        t2.setGravity(Gravity.CENTER);
        t2.setTextColor(solidAccent ? theme.accentFg : theme.muted);
        t2.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        t2.setPadding(0, dp(3), 0, 0);
        tile.addView(t2);
        return tile;
    }

    private void addBentoToRow(LinearLayout row, View tile, boolean addEndMargin) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, dp(90), 1f);
        if (addEndMargin) lp.setMarginEnd(dp(10));
        row.addView(tile, lp);
    }

    private TextView addSegmentedMetricRow(LinearLayout parent, String label, int filledSegments, int totalSegments) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams rLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rLp.topMargin = dp(11);

        TextView lbl = new TextView(this);
        lbl.setText(label);
        lbl.setTextColor(theme.text);
        lbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        row.addView(lbl, new LinearLayout.LayoutParams(dp(92), ViewGroup.LayoutParams.WRAP_CONTENT));

        // Segmented horizontal bar (exact Reference Image 1 "This week" bar motif!)
        LinearLayout segRow = new LinearLayout(this);
        segRow.setOrientation(LinearLayout.HORIZONTAL);
        for (int i = 0; i < totalSegments; i++) {
            View seg = new View(this);
            boolean filled = i < filledSegments;
            seg.setBackground(filled
                ? pillSolid(theme.accent, 3)
                : pillOutlined(Color.TRANSPARENT, theme.border, 3, 1.0f));
            LinearLayout.LayoutParams sLp = new LinearLayout.LayoutParams(0, dp(7), 1f);
            if (i < totalSegments - 1) sLp.setMarginEnd(dp(3));
            segRow.addView(seg, sLp);
        }
        LinearLayout.LayoutParams segWrapLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        segWrapLp.setMarginEnd(dp(10));
        row.addView(segRow, segWrapLp);

        TextView val = new TextView(this);
        val.setText("0");
        val.setGravity(Gravity.END);
        val.setTextColor(theme.muted);
        val.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        val.setTypeface(Typeface.DEFAULT_BOLD);
        row.addView(val, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        parent.addView(row, rLp);
        return val;
    }

    private void showCountPickerDialog() {
        String[] opts = {"15 canciones", "30 canciones", "50 canciones", "100 canciones", "Personalizado…"};
        int[] vals = {15, 30, 50, 100};
        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("¿Cuántas canciones generar?")
            .setItems(opts, (d, which) -> {
                if (which < vals.length) {
                    discoverCount = vals[which];
                    tileCountTitle.setText(String.valueOf(discoverCount));
                } else {
                    EditText et = makePillInput("Ej: 75");
                    et.setInputType(InputType.TYPE_CLASS_NUMBER);
                    et.setText(String.valueOf(discoverCount));
                    LinearLayout box = wrapDialogView(et);
                    new AlertDialog.Builder(this, dialogThemeId())
                        .setTitle("Cantidad personalizada (5 – 1500)")
                        .setView(box)
                        .setPositiveButton("Aceptar", (d2, w2) -> {
                            discoverCount = readTargetCount(et, discoverCount);
                            tileCountTitle.setText(String.valueOf(discoverCount));
                        })
                        .setNegativeButton("Cancelar", null)
                        .show();
                }
            })
            .show();
    }

    // ── Page 1: COMBINAR (Reference Image 1 Solid-Selected vs Outlined Pills) ─

    private View buildCombinePage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(16), dp(6), dp(16), dp(10));

        // 3 Operation Pills
        LinearLayout opRow = new LinearLayout(this);
        opRow.setOrientation(LinearLayout.HORIZONTAL);
        opUnionBtn = makePillButton("Unión", "union".equals(combineOp));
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

        combineSearchInput = makePillInput("Filtrar playlists…");
        combineSearchInput.setText(combineSearchFilter);
        combineSearchInput.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                combineSearchFilter = s == null ? "" : s.toString();
                if (combineAdapter != null) combineAdapter.refresh();
            }
            @Override public void afterTextChanged(Editable s) {}
        });
        LinearLayout.LayoutParams sLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sLp.topMargin = dp(8);
        page.addView(combineSearchInput, sLp);

        combineListView = new ListView(this);
        combineListView.setDivider(new ColorDrawable(Color.TRANSPARENT));
        combineListView.setDividerHeight(dp(7));
        combineAdapter = new CombineAdapter();
        combineListView.setAdapter(combineAdapter);
        combineListView.setOnItemClickListener((parent, view, pos, id) -> {
            Models.Playlist pl = combineAdapter.getItem(pos);
            if (pl == null) return;
            if (selectedCombineIds.contains(pl.id)) selectedCombineIds.remove(pl.id);
            else selectedCombineIds.add(pl.id);
            combineAdapter.notifyDataSetChanged();
            updateCombineButtonLabel();
        });
        LinearLayout.LayoutParams lLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        lLp.topMargin = dp(8);
        page.addView(combineListView, lLp);

        LinearLayout optRow = new LinearLayout(this);
        optRow.setOrientation(LinearLayout.HORIZONTAL);
        optRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams optLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        optLp.topMargin = dp(6);

        TextView maxLbl = new TextView(this);
        maxLbl.setText("Máx:");
        maxLbl.setTextColor(theme.muted);
        maxLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        optRow.addView(maxLbl);

        combineMaxInput = makePillInput("100");
        combineMaxInput.setText(String.valueOf(combineMaxCount));
        combineMaxInput.setInputType(InputType.TYPE_CLASS_NUMBER);
        combineMaxInput.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams mLp = new LinearLayout.LayoutParams(dp(60), ViewGroup.LayoutParams.WRAP_CONTENT);
        mLp.setMarginStart(dp(6));
        mLp.setMarginEnd(dp(8));
        optRow.addView(combineMaxInput, mLp);

        combineShuffleChk = new CheckBox(this);
        combineShuffleChk.setText("Mezclar");
        combineShuffleChk.setTextColor(theme.text);
        combineShuffleChk.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        combineShuffleChk.setChecked(combineShuffle);
        optRow.addView(combineShuffleChk);

        combineInterleaveChk = new CheckBox(this);
        combineInterleaveChk.setText("Espaciar");
        combineInterleaveChk.setTextColor(theme.text);
        combineInterleaveChk.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        combineInterleaveChk.setChecked(combineInterleave);
        LinearLayout.LayoutParams iLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        iLp.setMarginStart(dp(6));
        optRow.addView(combineInterleaveChk, iLp);
        page.addView(optRow, optLp);

        combineGoBtn = makePillButton("Combinar ahora", true);
        combineGoBtn.setOnClickListener(v -> onCombineClicked());
        LinearLayout.LayoutParams goLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        goLp.topMargin = dp(8);
        page.addView(combineGoBtn, goLp);

        return page;
    }

    private void setCombineOp(String op) {
        combineOp = op;
        stylePillButton(opUnionBtn, "union".equals(op));
        stylePillButton(opInterBtn, "intersection".equals(op));
        stylePillButton(opDiffBtn, "difference".equals(op));
    }

    private void updateCombineButtonLabel() {
        int n = selectedCombineIds.size();
        combineGoBtn.setText(n > 0 ? ("Combinar (" + n + " seleccionadas)") : "Combinar ahora");
    }

    // ── Page 2: PEGAR LISTA ──────────────────────────────────────────────────

    private View buildPastePage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(16), dp(6), dp(16), dp(12));

        TextView sub = new TextView(this);
        sub.setText("Pega un setlist, lista de Reddit o canciones (una por línea) y Ode las busca en Spotify.");
        sub.setTextColor(theme.muted);
        sub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        page.addView(sub);

        pasteEditor = new EditText(this);
        pasteEditor.setHint("1. Joji - SLOW DANCING IN THE DARK\n2. Radiohead - Weird Fishes\n3. Frank Ocean - Nights");
        pasteEditor.setText(lastPasteText);
        pasteEditor.setHintTextColor(theme.muted);
        pasteEditor.setTextColor(theme.text);
        pasteEditor.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        pasteEditor.setGravity(Gravity.TOP | Gravity.START);
        pasteEditor.setBackground(pillOutlined(theme.card, theme.border, 18, 1.2f));
        pasteEditor.setPadding(dp(14), dp(14), dp(14), dp(14));
        pasteEditor.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        LinearLayout.LayoutParams edLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        edLp.topMargin = dp(10);
        page.addView(pasteEditor, edLp);

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams rowLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rowLp.topMargin = dp(10);

        Button clearBtn = makePillButton("Limpiar", false);
        clearBtn.setOnClickListener(v -> pasteEditor.setText(""));

        resolveBtn = makePillButton("Buscar en Spotify", true);
        resolveBtn.setOnClickListener(v -> onResolvePastedClicked());

        LinearLayout.LayoutParams clLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        clLp.setMarginEnd(dp(8));
        row.addView(clearBtn, clLp);
        row.addView(resolveBtn, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        page.addView(row, rowLp);

        return page;
    }

    // ── Page 3: MI LISTA ─────────────────────────────────────────────────────

    private View buildMyListPage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(16), dp(6), dp(16), dp(8));

        myListTitle = new TextView(this);
        myListTitle.setTextColor(theme.text);
        myListTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        myListTitle.setTypeface(Typeface.DEFAULT_BOLD);
        page.addView(myListTitle);

        myListSub = new TextView(this);
        myListSub.setText(lastMyListSub);
        myListSub.setTextColor(theme.muted);
        myListSub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        page.addView(myListSub);

        HorizontalScrollView toolsScroll = new HorizontalScrollView(this);
        toolsScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout.LayoutParams tLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        tLp.topMargin = dp(8);

        LinearLayout toolsRow = new LinearLayout(this);
        toolsRow.setOrientation(LinearLayout.HORIZONTAL);

        Button interleaveBtn = makeChip("Espaciar artistas");
        interleaveBtn.setOnClickListener(v -> {
            if (previewTracks.isEmpty()) return;
            previewTracks = PlaylistEngine.smartInterleave(previewTracks);
            refreshMyListUi("Artistas espaciados.");
        });
        Button shuffleBtn = makeChip("Mezclar");
        shuffleBtn.setOnClickListener(v -> {
            if (previewTracks.isEmpty()) return;
            Collections.shuffle(previewTracks);
            refreshMyListUi("Lista mezclada.");
        });
        Button copyListBtn = makeChip("Copiar");
        copyListBtn.setOnClickListener(v -> copyTrackList(previewTracks));
        Button clearListBtn = makeChip("Vaciar");
        clearListBtn.setOnClickListener(v -> {
            previewTracks.clear();
            reserveTracks.clear();
            refreshMyListUi("Lista vacía.");
        });

        addChip(toolsRow, interleaveBtn);
        addChip(toolsRow, shuffleBtn);
        addChip(toolsRow, copyListBtn);
        addChip(toolsRow, clearListBtn);
        toolsScroll.addView(toolsRow);
        page.addView(toolsScroll, tLp);

        FrameLayout listBox = new FrameLayout(this);
        myListView = new ListView(this);
        myListView.setDivider(new ColorDrawable(Color.TRANSPARENT));
        myListView.setDividerHeight(dp(7));
        myListAdapter = new TrackListAdapter();
        myListView.setAdapter(myListAdapter);
        myListView.setOnItemClickListener((parent, view, pos, id) -> {
            if (pos >= 0 && pos < previewTracks.size()) showTrackActionDialog(pos);
        });
        listBox.addView(myListView, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        myListEmptyView = new TextView(this);
        myListEmptyView.setText("Todavía no hay canciones en Mi Lista.\nUsa Descubrir, Combinar, Pegar o Biblioteca.");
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

        // Clean Outlined Save Card
        LinearLayout saveCard = new LinearLayout(this);
        saveCard.setOrientation(LinearLayout.VERTICAL);
        saveCard.setBackground(pillOutlined(theme.card, theme.border, 18, 1.2f));
        saveCard.setPadding(dp(12), dp(10), dp(12), dp(10));
        LinearLayout.LayoutParams scLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        scLp.topMargin = dp(8);

        LinearLayout modeRow = new LinearLayout(this);
        modeRow.setOrientation(LinearLayout.HORIZONTAL);
        modeCreateBtn = makePillButton("Nueva", "create".equals(exportMode));
        modeCreateBtn.setOnClickListener(v -> setExportMode("create"));
        modeAppendBtn = makePillButton("Anexar", "append".equals(exportMode));
        modeAppendBtn.setOnClickListener(v -> setExportMode("append"));
        modeSyncBtn = makePillButton("Sync", "sync".equals(exportMode));
        modeSyncBtn.setOnClickListener(v -> setExportMode("sync"));

        LinearLayout.LayoutParams m1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        m1.setMarginEnd(dp(6));
        modeRow.addView(modeCreateBtn, m1);
        LinearLayout.LayoutParams m2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        m2.setMarginEnd(dp(6));
        modeRow.addView(modeAppendBtn, m2);
        modeRow.addView(modeSyncBtn, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        saveCard.addView(modeRow);

        exportNameInput = makePillInput("Nombre para tu playlist…");
        exportNameInput.setText(lastExportName);
        exportNameInput.setVisibility("create".equals(exportMode) ? View.VISIBLE : View.GONE);
        LinearLayout.LayoutParams nLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        nLp.topMargin = dp(8);
        saveCard.addView(exportNameInput, nLp);

        targetPlBtn = makePillButton(
            targetPlaylistName.isEmpty() ? "Elegir playlist destino ▾" : ("Destino: " + targetPlaylistName + " ▾"),
            false
        );
        targetPlBtn.setVisibility("create".equals(exportMode) ? View.GONE : View.VISIBLE);
        targetPlBtn.setOnClickListener(v -> showTargetPlaylistPicker());
        LinearLayout.LayoutParams tgtLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        tgtLp.topMargin = dp(8);
        saveCard.addView(targetPlBtn, tgtLp);

        LinearLayout saveBottom = new LinearLayout(this);
        saveBottom.setOrientation(LinearLayout.HORIZONTAL);
        saveBottom.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams sbLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sbLp.topMargin = dp(8);

        dryRunChk = new CheckBox(this);
        dryRunChk.setText("Simular");
        dryRunChk.setTextColor(theme.text);
        dryRunChk.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);

        exportBtn = makePillButton("Guardar en Spotify", true);
        exportBtn.setOnClickListener(v -> onExportClicked());

        LinearLayout.LayoutParams drLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        drLp.setMarginEnd(dp(8));
        saveBottom.addView(dryRunChk, drLp);
        saveBottom.addView(exportBtn, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        saveCard.addView(saveBottom, sbLp);

        page.addView(saveCard, scLp);
        return page;
    }

    private void setExportMode(String mode) {
        exportMode = mode;
        stylePillButton(modeCreateBtn, "create".equals(mode));
        stylePillButton(modeAppendBtn, "append".equals(mode));
        stylePillButton(modeSyncBtn, "sync".equals(mode));
        boolean isCreate = "create".equals(mode);
        exportNameInput.setVisibility(isCreate ? View.VISIBLE : View.GONE);
        targetPlBtn.setVisibility(isCreate ? View.GONE : View.VISIBLE);
    }

    // ── Page 4: BIBLIOTECA (Circular Stat Rings + Pill List) ─────────────────

    private View buildLibraryPage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(16), dp(6), dp(16), dp(8));

        // 3 Circular Stat Rings (like "Progress" screen in Reference Image 1!)
        LinearLayout ringsRow = new LinearLayout(this);
        ringsRow.setOrientation(LinearLayout.HORIZONTAL);
        ringsRow.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams rrLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rrLp.bottomMargin = dp(10);

        ringPlsNum = addCircularStatBadge(ringsRow, "Playlists", () -> showPlaylistsOverview());
        ringTracksNum = addCircularStatBadge(ringsRow, "Canciones", () -> showPlaylistsOverview());
        ringArtistsNum = addCircularStatBadge(ringsRow, "Artistas", () -> runLibraryQuery("¿Qué artistas tengo?"));
        page.addView(ringsRow, rrLp);

        LinearLayout askRow = new LinearLayout(this);
        askRow.setOrientation(LinearLayout.HORIZONTAL);
        askRow.setGravity(Gravity.CENTER_VERTICAL);

        queryInput = makePillInput("Ej: canciones de Joji…");
        queryInput.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        queryInput.setOnEditorActionListener((v, actionId, event) -> {
            hideKeyboard();
            runLibraryQuery(queryInput.getText().toString());
            return true;
        });

        Button askBtn = makePillButton("Buscar", true);
        askBtn.setOnClickListener(v -> {
            hideKeyboard();
            runLibraryQuery(queryInput.getText().toString());
        });

        LinearLayout.LayoutParams inLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        inLp.setMarginEnd(dp(8));
        askRow.addView(queryInput, inLp);
        askRow.addView(askBtn, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        page.addView(askRow);

        HorizontalScrollView chipsScroll = new HorizontalScrollView(this);
        chipsScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout.LayoutParams chipsLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        chipsLp.topMargin = dp(8);

        LinearLayout chipsRow = new LinearLayout(this);
        chipsRow.setOrientation(LinearLayout.HORIZONTAL);

        Button chipPls = makeChip("Mis playlists");
        chipPls.setOnClickListener(v -> showPlaylistsOverview());
        Button chipArtists = makeChip("Artistas");
        chipArtists.setOnClickListener(v -> runLibraryQuery("¿Qué artistas tengo?"));
        chipArtist = makeChip("Canciones de Billie Eilish");
        chipArtist.setOnClickListener(v -> {
            String top = LibraryQA.topArtist(playlists);
            runLibraryQuery("Dame todas las canciones que tenga de " + (top != null ? top : "Billie Eilish"));
        });

        addChip(chipsRow, chipPls);
        addChip(chipsRow, chipArtists);
        addChip(chipsRow, chipArtist);
        chipsScroll.addView(chipsRow);
        page.addView(chipsScroll, chipsLp);

        LinearLayout resBar = new LinearLayout(this);
        resBar.setOrientation(LinearLayout.HORIZONTAL);
        resBar.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams resLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        resLp.topMargin = dp(8);
        resLp.bottomMargin = dp(6);

        summaryLabel = new TextView(this);
        summaryLabel.setText("Conecta Spotify para ver tus playlists.");
        summaryLabel.setTextColor(theme.text);
        summaryLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        summaryLabel.setTypeface(Typeface.DEFAULT_BOLD);

        sendToMyListBtn = makePillButton("→ Mi Lista", true);
        sendToMyListBtn.setVisibility(View.GONE);
        sendToMyListBtn.setOnClickListener(v -> sendLibraryMatchesToMyList());

        copyBtn = makeChip("Copiar");
        copyBtn.setVisibility(View.GONE);
        copyBtn.setOnClickListener(v -> copyLibraryResult());

        resBar.addView(summaryLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams sendLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sendLp.setMarginStart(dp(6));
        resBar.addView(sendToMyListBtn, sendLp);

        LinearLayout.LayoutParams cpLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cpLp.setMarginStart(dp(6));
        resBar.addView(copyBtn, cpLp);
        page.addView(resBar, resLp);

        FrameLayout box = new FrameLayout(this);
        libraryList = new ListView(this);
        libraryList.setDivider(new ColorDrawable(Color.TRANSPARENT));
        libraryList.setDividerHeight(dp(7));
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

    private TextView addCircularStatBadge(LinearLayout row, String label, Runnable onClick) {
        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setGravity(Gravity.CENTER);
        col.setOnClickListener(v -> onClick.run());

        TextView lbl = new TextView(this);
        lbl.setText(label);
        lbl.setTextColor(theme.muted);
        lbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
        lbl.setPadding(0, 0, 0, dp(4));
        col.addView(lbl);

        TextView circle = new TextView(this);
        circle.setText("0");
        circle.setGravity(Gravity.CENTER);
        circle.setTextColor(theme.text);
        circle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        circle.setTypeface(Typeface.DEFAULT_BOLD);
        circle.setBackground(circleOutlined(theme.inputBg, theme.border, 1.4f));
        col.addView(circle, new LinearLayout.LayoutParams(dp(58), dp(58)));

        row.addView(col, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        return circle;
    }

    // ── Menus & Theme Picker (All 18 PC Themes!) ─────────────────────────────

    private void showMainMenuDialog() {
        String updLabel = (availableUpdate != null && availableUpdate.updateAvailable)
            ? "⬇ Actualizaciones (¡NUEVA VERSIÓN!)"
            : "⬇ Actualizaciones (OTA)";
        String[] items = {
            "🎨 Cambiar tema (" + theme.name + ")",
            "🔄 Leer playlists de Spotify",
            "🚫 Exclusiones, Filtros y Lista Negra",
            updLabel,
            "👤 Cuenta Spotify"
        };
        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Ode Playlist Studio")
            .setItems(items, (d, which) -> {
                if (which == 0) showThemePickerDialog();
                else if (which == 1) syncPlaylists();
                else if (which == 2) showFiltersDialog();
                else if (which == 3) showUpdateDialog();
                else if (which == 4) showConnectDialog();
            })
            .show();
    }

    private void showThemePickerDialog() {
        ScrollView scroll = new ScrollView(this);
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setPadding(dp(16), dp(10), dp(16), dp(10));

        final AlertDialog[] dlgRef = new AlertDialog[1];
        for (final UiThemes.Theme t : UiThemes.ALL) {
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setPadding(dp(12), dp(10), dp(12), dp(10));
            boolean isCurrent = t.name.equals(theme.name);
            row.setBackground(isCurrent
                ? pillOutlined(t.bg, t.accent, 14, 2.0f)
                : pillOutlined(t.bg, t.border, 14, 1.0f));

            View dot = new View(this);
            dot.setBackground(circleOutlined(t.accent, t.text, 1.0f));
            LinearLayout.LayoutParams dLp = new LinearLayout.LayoutParams(dp(20), dp(20));
            dLp.setMarginEnd(dp(10));
            row.addView(dot, dLp);

            TextView nameTv = new TextView(this);
            nameTv.setText(t.name);
            nameTv.setTextColor(t.text);
            nameTv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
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
            rLp.bottomMargin = dp(7);
            list.addView(row, rLp);
        }
        scroll.addView(list);

        dlgRef[0] = new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Tema de color (" + UiThemes.ALL.length + ")")
            .setView(scroll)
            .setNegativeButton("Cerrar", null)
            .show();
    }

    // ── Actions: Discover / Deep Cuts / Radar / Combine / Paste / Export ─────

    private int readTargetCount(EditText field, int fallback) {
        try {
            int v = Integer.parseInt(field.getText().toString().trim());
            return Math.max(5, Math.min(1500, v));
        } catch (Exception e) {
            return fallback;
        }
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

    private void onDiscoverGenerate(boolean forceRandom) {
        if (!requireConnected()) return;
        clearError();
        hideKeyboard();
        List<String> seeds = forceRandom
            ? Collections.emptyList()
            : PlaylistEngine.parseCsvTokens(seedInput.getText().toString());
        Models.FilterConfig cfg = new Models.FilterConfig(discoverCount, explicitMode);
        List<Models.Track> excluded = collectExcludedTracks(null);
        List<Models.Playlist> libSnap = new ArrayList<>(playlists);
        Set<String> dismSnap = new HashSet<>(dismissedIds);

        setBusy(true, forceRandom || seeds.isEmpty() ? "Generando playlist Random…" : "Buscando en Spotify…");
        executor.execute(() -> {
            try {
                Models.ProposalBundle bundle = api.discoverTracks(
                    seeds, excluded, libSnap, dismSnap, blacklist, cfg,
                    msg -> runOnUiThread(() -> {
                        if (!isFinishing() && !isDestroyed()) statusLabel.setText(msg);
                    })
                );
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    String defaultName = seeds.isEmpty() ? "Ode — Random Discovery" : ("Ode — " + String.join(", ", seeds));
                    loadBundleIntoMyList(bundle, defaultName, "Descubrimiento");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    showError("Error generando playlist: " + safeMsg(e));
                });
            }
        });
    }

    private void onDeepCutsClicked() {
        if (!requireConnected()) return;
        List<String> artists = PlaylistEngine.parseCsvTokens(seedInput.getText().toString());
        if (artists.isEmpty()) {
            String top = LibraryQA.topArtist(playlists);
            if (top != null) {
                artists = Collections.singletonList(top);
                seedInput.setText(top);
            } else {
                showError("Escribe al menos un artista para explorar sus Deep Cuts.");
                return;
            }
        }
        clearError();
        hideKeyboard();
        Models.FilterConfig cfg = new Models.FilterConfig(Math.max(30, discoverCount), explicitMode);
        List<Models.Track> excluded = collectExcludedTracks(null);
        Set<String> dismSnap = new HashSet<>(dismissedIds);
        final List<String> finalArtists = artists;

        setBusy(true, "Explorando Deep Cuts…");
        executor.execute(() -> {
            try {
                Models.ProposalBundle bundle = api.discoverDeepCuts(
                    finalArtists, excluded, dismSnap, blacklist, cfg,
                    msg -> runOnUiThread(() -> {
                        if (!isFinishing() && !isDestroyed()) statusLabel.setText(msg);
                    })
                );
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    loadBundleIntoMyList(bundle, "Deep Cuts — " + String.join(", ", finalArtists), "Deep Cuts");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    showError("Error en Deep Cuts: " + safeMsg(e));
                });
            }
        });
    }

    private void onRadarClicked() {
        if (!requireConnected()) return;
        List<String> artists = PlaylistEngine.parseCsvTokens(seedInput.getText().toString());
        if (artists.isEmpty()) {
            String top = LibraryQA.topArtist(playlists);
            if (top != null) {
                artists = Collections.singletonList(top);
                seedInput.setText(top);
            } else {
                showError("Escribe uno o más artistas para buscar sus estrenos (90 días).");
                return;
            }
        }
        clearError();
        hideKeyboard();
        Models.FilterConfig cfg = new Models.FilterConfig(discoverCount, explicitMode);
        List<Models.Track> excluded = collectExcludedTracks(null);
        Set<String> dismSnap = new HashSet<>(dismissedIds);
        final List<String> finalArtists = artists;

        setBusy(true, "Buscando estrenos de los últimos 90 días…");
        executor.execute(() -> {
            try {
                Models.ProposalBundle bundle = api.findNewReleases(
                    finalArtists, 90, excluded, dismSnap, blacklist, cfg,
                    msg -> runOnUiThread(() -> {
                        if (!isFinishing() && !isDestroyed()) statusLabel.setText(msg);
                    })
                );
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    if (bundle.curation.tracks.isEmpty()) {
                        refreshAllState();
                        showError("Sin lanzamientos en los últimos 90 días para: " + String.join(", ", finalArtists));
                    } else {
                        loadBundleIntoMyList(bundle, "Estrenos 90d — " + String.join(", ", finalArtists), "Estrenos 90d");
                    }
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    showError("Error en Estrenos 90d: " + safeMsg(e));
                });
            }
        });
    }

    private void onCombineClicked() {
        if (selectedCombineIds.isEmpty()) {
            showError("Marca al menos una playlist para combinar.");
            return;
        }
        clearError();
        hideKeyboard();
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
            showError("Las playlists seleccionadas no tienen canciones leídas. Usa ☰ → Leer playlists.");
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

        if (combineShuffleChk.isChecked()) {
            Collections.shuffle(candidates);
        } else if (combineInterleaveChk.isChecked()) {
            candidates = PlaylistEngine.smartInterleave(candidates);
        }

        combineMaxCount = readTargetCount(combineMaxInput, 100);
        Models.FilterConfig cfg = new Models.FilterConfig(combineMaxCount, explicitMode);
        Models.ProposalBundle bundle = PlaylistEngine.curateWithReserve(
            candidates, excluded, dismissedIds, blacklist, cfg
        );
        String suggested = names.size() == 1 ? (names.get(0) + " (Mix)") : ("Mix — " + names.get(0) + " + " + (names.size() - 1));
        loadBundleIntoMyList(bundle, suggested, "Combinación");
    }

    private void onResolvePastedClicked() {
        if (!requireConnected()) return;
        String raw = pasteEditor.getText().toString().trim();
        if (raw.isEmpty()) {
            showError("Pega al menos una línea con nombre de canción o artista.");
            return;
        }
        clearError();
        hideKeyboard();
        setBusy(true, "Buscando canciones en Spotify…");
        executor.execute(() -> {
            try {
                Models.ResolveResult res = api.resolveFreeform(raw, msg ->
                    runOnUiThread(() -> {
                        if (!isFinishing() && !isDestroyed()) statusLabel.setText(msg);
                    })
                );
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    previewTracks = new ArrayList<>(res.matched);
                    reserveTracks = new ArrayList<>();
                    lastExportName = "Ode — Setlist";
                    exportNameInput.setText(lastExportName);
                    String sub = res.matched.size() + " encontradas"
                        + (res.unmatched.isEmpty() ? "" : (" · " + res.unmatched.size() + " sin coincidencia"));
                    refreshMyListUi(sub);
                    refreshAllState();
                    selectTab(TAB_MYLIST);
                    if (!res.unmatched.isEmpty()) {
                        showError("Sin coincidencia (" + res.unmatched.size() + "): "
                            + String.join(", ", res.unmatched.subList(0, Math.min(5, res.unmatched.size()))));
                    }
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
    }

    private void loadBundleIntoMyList(Models.ProposalBundle bundle, String suggestedName, String label) {
        previewTracks = new ArrayList<>(bundle.curation.tracks);
        reserveTracks = new ArrayList<>(bundle.reserveTracks);
        lastExportName = suggestedName;
        exportNameInput.setText(suggestedName);
        Models.CurationResult c = bundle.curation;
        String sub = c.tracks.size() + " canciones · "
            + c.removedDuplicates + " dups · "
            + c.removedExcluded + " excluidas · "
            + reserveTracks.size() + " reserva";
        refreshMyListUi(sub);
        refreshAllState();
        selectTab(TAB_MYLIST);
        toast(label + ": " + c.tracks.size() + " canciones listas");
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

        setBusy(true, dryRun ? "Simulando exportación…" : "Guardando en Spotify…");
        executor.execute(() -> {
            try {
                Models.ExportReport rep = api.exportTracks(snap, mode, plName, tgtId, tgtName, dryRun, msg ->
                    runOnUiThread(() -> {
                        if (!isFinishing() && !isDestroyed()) statusLabel.setText(msg);
                    })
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
                        .setTitle(rep.dryRun ? "Resultado de simulación" : "Guardado en Spotify")
                        .setMessage(msg)
                        .setPositiveButton("OK", null)
                        .show();
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    setBusy(false, null);
                    refreshAllState();
                    showError("Error guardando en Spotify: " + safeMsg(e));
                });
            }
        });
    }

    private void showTrackActionDialog(int pos) {
        Models.Track t = previewTracks.get(pos);
        List<String> opts = new ArrayList<>();
        opts.add("▶ Abrir en Spotify");
        if (!reserveTracks.isEmpty()) opts.add("🔄 Reemplazar con otra (" + reserveTracks.size() + " en reserva)");
        opts.add("✕ Quitar de Mi Lista");
        opts.add("🚫 Nunca más esta canción (Lista Negra)");
        if (!t.artists.isEmpty()) opts.add("🚫 Nunca más " + t.artists.get(0) + " (Lista Negra)");
        opts.add("📋 Copiar título y artista");

        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle(t.name + " — " + t.artistsDisplay())
            .setItems(opts.toArray(new String[0]), (d, which) -> {
                String picked = opts.get(which);
                if (picked.startsWith("▶")) {
                    openTrackInSpotify(t);
                } else if (picked.startsWith("🔄")) {
                    dismissedIds.add(t.id);
                    Models.Track rep = reserveTracks.remove(0);
                    previewTracks.set(pos, rep);
                    refreshMyListUi("Reemplazada por " + rep.name + " (" + reserveTracks.size() + " reserva)");
                } else if (picked.startsWith("✕")) {
                    dismissedIds.add(t.id);
                    previewTracks.remove(pos);
                    refreshMyListUi(previewTracks.size() + " canciones en Mi Lista");
                } else if (picked.contains("esta canción")) {
                    blacklist.addTrack(t.id);
                    previewTracks.remove(pos);
                    refreshMyListUi("Bloqueada en Lista Negra.");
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
            showError("No hay playlists propias cargadas. Usa ☰ → Leer playlists primero.");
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

    // ── Library Q&A Handlers ─────────────────────────────────────────────────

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
            Models.ArtistCount ac = lastLibraryResult.artists.get(position);
            runLibraryQuery("Canciones de " + ac.artist);
            return;
        }
        if (!lastLibraryResult.matches.isEmpty() && position < lastLibraryResult.matches.size()) {
            openTrackInSpotify(lastLibraryResult.matches.get(position).track);
        }
    }

    // ── Dialogs: Filters, Blacklist, Connect, OTA Updates ────────────────────

    private void showFiltersDialog() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(18), dp(12), dp(18), dp(8));

        TextView expLbl = new TextView(this);
        expLbl.setText("Contenido explícito:");
        expLbl.setTextColor(theme.text);
        expLbl.setTypeface(Typeface.DEFAULT_BOLD);
        expLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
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
        Runnable refreshExpBtns = () -> {
            stylePillButton(eAny, chosenMode[0] == Models.ExplicitMode.ANY);
            stylePillButton(eNo, chosenMode[0] == Models.ExplicitMode.EXCLUDE);
            stylePillButton(eOnly, chosenMode[0] == Models.ExplicitMode.ALLOW_ONLY);
        };
        refreshExpBtns.run();
        eAny.setOnClickListener(v -> { chosenMode[0] = Models.ExplicitMode.ANY; refreshExpBtns.run(); });
        eNo.setOnClickListener(v -> { chosenMode[0] = Models.ExplicitMode.EXCLUDE; refreshExpBtns.run(); });
        eOnly.setOnClickListener(v -> { chosenMode[0] = Models.ExplicitMode.ALLOW_ONLY; refreshExpBtns.run(); });

        LinearLayout.LayoutParams ep1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        ep1.setMarginEnd(dp(4));
        expRow.addView(eAny, ep1);
        LinearLayout.LayoutParams ep2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        ep2.setMarginEnd(dp(4));
        expRow.addView(eNo, ep2);
        expRow.addView(eOnly, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        box.addView(expRow, expLp);

        TextView exLbl = new TextView(this);
        exLbl.setText("Evitar canciones de estas playlists (" + excludedPlaylistIds.size() + "):");
        exLbl.setTextColor(theme.text);
        exLbl.setTypeface(Typeface.DEFAULT_BOLD);
        exLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        box.addView(exLbl);

        final Set<String> tempExcl = new HashSet<>(excludedPlaylistIds);
        ScrollView plScroll = new ScrollView(this);
        LinearLayout plBox = new LinearLayout(this);
        plBox.setOrientation(LinearLayout.VERTICAL);
        if (playlists.isEmpty()) {
            TextView none = new TextView(this);
            none.setText("Lee tus playlists primero para poder excluirlas.");
            none.setTextColor(theme.muted);
            none.setPadding(0, dp(8), 0, dp(8));
            plBox.addView(none);
        } else {
            for (Models.Playlist pl : playlists) {
                if (pl.tracks.isEmpty()) continue;
                CheckBox cb = new CheckBox(this);
                cb.setText(pl.name + " (" + pl.tracks.size() + ")");
                cb.setTextColor(theme.text);
                cb.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
                cb.setChecked(tempExcl.contains(pl.id));
                cb.setOnCheckedChangeListener((buttonView, isChecked) -> {
                    if (isChecked) tempExcl.add(pl.id);
                    else tempExcl.remove(pl.id);
                });
                plBox.addView(cb);
            }
        }
        plScroll.addView(plBox);
        LinearLayout.LayoutParams scLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(210));
        scLp.topMargin = dp(6);
        box.addView(plScroll, scLp);

        Button blBtn = makeChip("Lista Negra (" + blacklist.totalCount() + ")");
        blBtn.setOnClickListener(v -> showBlacklistDialog());
        LinearLayout.LayoutParams blLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        blLp.topMargin = dp(10);
        box.addView(blBtn, blLp);

        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Exclusiones y Filtros")
            .setView(box)
            .setPositiveButton("Guardar", (d, w) -> {
                excludedPlaylistIds.clear();
                excludedPlaylistIds.addAll(tempExcl);
                explicitMode = chosenMode[0];
                refreshAllState();
                toast("Filtros guardados (" + excludedPlaylistIds.size() + " excluidas)");
            })
            .setNeutralButton("Limpiar", (d, w) -> {
                excludedPlaylistIds.clear();
                explicitMode = Models.ExplicitMode.ANY;
                refreshAllState();
                toast("Filtros limpiados");
            })
            .setNegativeButton("Cancelar", null)
            .show();
    }

    private void showBlacklistDialog() {
        List<String> items = new ArrayList<>();
        List<String> artists = blacklist.getArtists();
        List<String> tracks = blacklist.getTrackIds();
        for (String a : artists) items.add("Artista: " + a);
        for (String t : tracks) items.add("Track ID: " + t);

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
                toast("Quitado de la Lista Negra");
            })
            .setNeutralButton("Vaciar todo", (d, w) -> {
                blacklist.clear();
                refreshAllState();
                toast("Lista Negra vaciada");
            })
            .setNegativeButton("Cerrar", null)
            .show();
    }

    private void showConnectDialog() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(14), dp(20), dp(8));

        TextView info = new TextView(this);
        info.setText(
            "1. En Spotify Developer Dashboard agrega este Redirect URI exacto:\n"
            + SpotifyApi.REDIRECT_URI
            + "\n\n2. En 'User Management' agrega tu correo de Spotify."
            + "\n\n3. Pega tu Client ID aquí:"
        );
        info.setTextColor(theme.text);
        info.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        box.addView(info);

        Button copyUriBtn = makeChip("Copiar Redirect URI");
        copyUriBtn.setOnClickListener(v -> copyText(SpotifyApi.REDIRECT_URI));
        LinearLayout.LayoutParams copyUriLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        copyUriLp.topMargin = dp(8);
        copyUriLp.bottomMargin = dp(10);
        box.addView(copyUriBtn, copyUriLp);

        EditText clientInput = makePillInput("Spotify Client ID");
        clientInput.setText(api.getClientId());
        box.addView(clientInput, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        Button manualCallbackBtn = makeChip("¿No regresó del navegador? Pegar enlace");
        manualCallbackBtn.setOnClickListener(v -> {
            api.setClientId(clientInput.getText().toString());
            showManualCallbackDialog();
        });
        LinearLayout.LayoutParams manualLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        manualLp.topMargin = dp(10);
        box.addView(manualCallbackBtn, manualLp);

        AlertDialog.Builder b = new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Cuenta Spotify")
            .setView(box)
            .setPositiveButton("Autorizar en navegador", (d, w) -> {
                api.setClientId(clientInput.getText().toString());
                clearError();
                try {
                    String url = api.buildAuthUrl();
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                } catch (ActivityNotFoundException e) {
                    showError("No se encontró un navegador instalado para abrir Spotify.");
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

    private void showManualCallbackDialog() {
        EditText input = makePillInput("odeplaylists://callback?code=...");
        new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Pegar retorno de Spotify")
            .setView(wrapDialogView(input))
            .setPositiveButton("Conectar", (d, w) -> {
                String raw = input.getText().toString().trim();
                if (raw.isEmpty()) return;
                if (raw.contains("://") && raw.contains("code=")) processCallbackUri(Uri.parse(raw));
                else completeAuthExchange(raw, null);
            })
            .setNegativeButton("Cancelar", null)
            .show();
    }

    // ── Auto-Updater (OTA) ───────────────────────────────────────────────────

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
            updateBannerText.setText("⬇ Nueva versión " + ver + " disponible");
        }
    }

    private void showUpdateDialog() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(14), dp(20), dp(8));

        TextView currentTv = new TextView(this);
        currentTv.setText("Versión instalada: v" + updater.getInstalledVersionName()
            + " (código " + updater.getInstalledVersionCode() + ")");
        currentTv.setTextColor(theme.muted);
        currentTv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        box.addView(currentTv);

        if (availableUpdate != null && availableUpdate.updateAvailable) {
            TextView newTv = new TextView(this);
            String ver = availableUpdate.versionName.isEmpty()
                ? ("código " + availableUpdate.versionCode)
                : ("v" + availableUpdate.versionName);
            String notes = availableUpdate.notes.isEmpty() ? "" : ("\n" + availableUpdate.notes);
            newTv.setText("✨ Disponible: " + ver + notes);
            newTv.setTextColor(theme.accent);
            newTv.setTypeface(Typeface.DEFAULT_BOLD);
            newTv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
            LinearLayout.LayoutParams nLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            nLp.topMargin = dp(8);
            box.addView(newTv, nLp);
        }

        TextView repoLbl = new TextView(this);
        repoLbl.setText("Repositorio GitHub (usuario/repo) o URL de version.json:");
        repoLbl.setTextColor(theme.text);
        repoLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        LinearLayout.LayoutParams rLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rLp.topMargin = dp(12);
        box.addView(repoLbl, rLp);

        EditText repoInput = makePillInput("Ej: AlejandroG-code/ode-playlists");
        repoInput.setText(updater.getUpdateSource());
        LinearLayout.LayoutParams riLp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        riLp.topMargin = dp(6);
        box.addView(repoInput, riLp);

        AlertDialog.Builder b = new AlertDialog.Builder(this, dialogThemeId())
            .setTitle("Actualizaciones (OTA)")
            .setView(box)
            .setNegativeButton("Cerrar", null);

        if (availableUpdate != null && availableUpdate.updateAvailable) {
            final AppUpdater.ReleaseInfo rel = availableUpdate;
            b.setPositiveButton("⬇ Descargar e instalar", (d, w) -> {
                updater.setUpdateSource(repoInput.getText().toString());
                downloadAndInstallUpdate(rel);
            });
            b.setNeutralButton("Buscar de nuevo", (d, w) -> {
                updater.setUpdateSource(repoInput.getText().toString());
                requestNotificationPermissionIfNeeded();
                checkUpdatesAsync(false);
            });
        } else {
            b.setPositiveButton("Guardar y buscar", (d, w) -> {
                updater.setUpdateSource(repoInput.getText().toString());
                requestNotificationPermissionIfNeeded();
                if (!updater.getUpdateSource().isEmpty()) checkUpdatesAsync(false);
                else toast("Actualizaciones automáticas desactivadas.");
            });
        }
        b.show();
    }

    private void checkUpdatesAsync(boolean silent) {
        if (!silent) {
            clearError();
            setBusy(true, "Buscando actualizaciones…");
        }
        executor.execute(() -> {
            try {
                AppUpdater.ReleaseInfo info = updater.checkForUpdate();
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    if (!silent) setBusy(false, null);
                    availableUpdate = info;
                    updateBannerState();
                    refreshAllState();
                    if (info != null && info.updateAvailable) {
                        updater.maybeNotifyNewVersion(info);
                        if (!silent) showUpdateDialog();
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
                        showError("Error buscando actualización: " + safeMsg(e));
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
                            statusLabel.setText("Descargando actualización: " + pct + "%…");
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
                            .setMessage("Activa \"Permitir desde esta fuente\" para Ode Playlists. Al volver se instalará automáticamente.")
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
        setBusy(true, "Leyendo tu biblioteca de Spotify…");
        executor.execute(() -> {
            try {
                Models.SyncResult sync = api.fetchAllPlaylists((cur, total, name) ->
                    runOnUiThread(() -> {
                        if (isFinishing() || isDestroyed()) return;
                        statusLabel.setText(total > 0 ? ("Leyendo " + cur + "/" + total + ": " + name) : ("Leyendo " + name));
                    })
                );
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    playlists = sync.playlists;
                    setBusy(false, null);
                    refreshAllState();
                    showPlaylistsOverview();
                    int totalTracks = LibraryQA.totalTrackCount(playlists);
                    if (playlists.isEmpty()) {
                        showError("Spotify no devolvió ninguna playlist para esta cuenta.");
                    } else {
                        String msg = "Listo: " + playlists.size() + " playlists · " + totalTracks + " canciones";
                        if (sync.restrictedCount > 0) msg += " (" + sync.restrictedCount + " restringidas)";
                        toast(msg);
                    }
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

        if (api.isConnected() && !user.isEmpty()) {
            avatarBtn.setText(user.substring(0, 1));
            avatarBtn.setBackground(circleOutlined(theme.accent, theme.accent, 1.5f));
            avatarBtn.setTextColor(theme.accentFg);
        } else {
            avatarBtn.setText("👤");
            avatarBtn.setBackground(circleOutlined(theme.card, theme.text, 1.5f));
            avatarBtn.setTextColor(theme.text);
        }

        String conn = api.isConnected() ? (user.isEmpty() ? "Conectado" : user) : "Sin conectar";
        if (!busy) {
            statusLabel.setText(conn + "  ·  " + plCnt + " playlists  ·  " + trCnt + " canciones");
        }

        int filterBadges = excludedPlaylistIds.size() + blacklist.totalCount()
            + (explicitMode != Models.ExplicitMode.ANY ? 1 : 0);
        if (tileFiltersSub != null) {
            tileFiltersSub.setText(filterBadges == 0 ? "Sin filtros" : (filterBadges + " activos"));
        }
        if (barPlsVal != null) barPlsVal.setText(String.valueOf(plCnt));
        if (barTracksVal != null) barTracksVal.setText(String.valueOf(trCnt));
        if (barArtistsVal != null) barArtistsVal.setText(String.valueOf(artCnt));
        if (barFiltersVal != null) barFiltersVal.setText(theme.name);

        if (ringPlsNum != null) ringPlsNum.setText(String.valueOf(plCnt));
        if (ringTracksNum != null) ringTracksNum.setText(String.valueOf(trCnt));
        if (ringArtistsNum != null) ringArtistsNum.setText(String.valueOf(artCnt));

        String top = LibraryQA.topArtist(playlists);
        if (chipArtist != null) chipArtist.setText("Canciones de " + (top != null ? top : "Billie Eilish"));

        dockLabels[TAB_MYLIST].setText(previewTracks.isEmpty() ? "LISTA" : ("LISTA (" + previewTracks.size() + ")"));
        if (combineAdapter != null) combineAdapter.refresh();
        updateCombineButtonLabel();
        refreshMyListUi(null);
    }

    private void refreshMyListUi(String subtitle) {
        if (subtitle != null) lastMyListSub = subtitle;
        myListTitle.setText("Mi Lista (" + previewTracks.size() + ")");
        myListSub.setText(lastMyListSub);
        dockLabels[TAB_MYLIST].setText(previewTracks.isEmpty() ? "LISTA" : ("LISTA (" + previewTracks.size() + ")"));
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
            if (!api.isConnected()) {
                libraryEmptyView.setText("Toca tu avatar arriba a la izquierda para conectar Spotify.");
            } else if (playlists.isEmpty()) {
                libraryEmptyView.setText("Toca ☰ → Leer playlists para cargar tu biblioteca.");
            } else {
                libraryEmptyView.setText("Sin resultados.\nToca \"Mis playlists\" para volver.");
            }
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
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(track.uri)));
                return;
            } catch (ActivityNotFoundException ignored) {}
        }
        if (!track.id.isEmpty()) {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW,
                    Uri.parse("https://open.spotify.com/track/" + track.id)));
                return;
            } catch (ActivityNotFoundException ignored) {}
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
            toast("Copiado al portapapeles");
        }
    }

    private void setBusy(boolean isBusy, String msg) {
        this.busy = isBusy;
        progressBar.setVisibility(isBusy ? View.VISIBLE : View.GONE);
        if (tileGenerate != null) tileGenerate.setEnabled(!isBusy);
        if (tileDeepCuts != null) tileDeepCuts.setEnabled(!isBusy);
        if (tileRadar != null) tileRadar.setEnabled(!isBusy);
        if (tileRandom != null) tileRandom.setEnabled(!isBusy);
        if (combineGoBtn != null) combineGoBtn.setEnabled(!isBusy);
        if (resolveBtn != null) resolveBtn.setEnabled(!isBusy);
        if (exportBtn != null) exportBtn.setEnabled(!isBusy);
        if (msg != null) statusLabel.setText(msg);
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

    // ── Styled Component Builders (Reference Image 1 Pills & Outlines) ───────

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
        et.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        et.setSingleLine(true);
        et.setBackground(pillOutlined(theme.inputBg, theme.border, 16, 1.0f));
        et.setPadding(dp(14), dp(10), dp(14), dp(10));
        return et;
    }

    private Button makePillButton(String text, boolean solidAccent) {
        Button b = new Button(this);
        b.setText(text);
        b.setAllCaps(false);
        b.setSingleLine(true);
        b.setEllipsize(TextUtils.TruncateAt.END);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
        b.setPadding(dp(14), dp(7), dp(14), dp(7));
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

    private int dp(int v) {
        return Math.round(TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    // ── Adapters (Reference Image 1 Pill Rows) ───────────────────────────────

    private final class CombineAdapter extends BaseAdapter {
        private List<Models.Playlist> visible = new ArrayList<>();

        void refresh() {
            String q = LibraryQA.normalize(combineSearchFilter);
            List<Models.Playlist> next = new ArrayList<>();
            for (Models.Playlist pl : playlists) {
                if (pl.tracks.isEmpty()) continue;
                if (q.isEmpty() || LibraryQA.normalize(pl.name).contains(q)) next.add(pl);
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
            TextView sub;
            TextView check;
            if (convertView == null) {
                row = new LinearLayout(MainActivity.this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                row.setGravity(Gravity.CENTER_VERTICAL);
                row.setPadding(dp(16), dp(11), dp(16), dp(11));

                LinearLayout col = new LinearLayout(MainActivity.this);
                col.setOrientation(LinearLayout.VERTICAL);
                title = new TextView(MainActivity.this);
                title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
                title.setTypeface(Typeface.DEFAULT_BOLD);
                col.addView(title);

                sub = new TextView(MainActivity.this);
                sub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11.5f);
                col.addView(sub);
                row.addView(col, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

                check = new TextView(MainActivity.this);
                check.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
                check.setTypeface(Typeface.DEFAULT_BOLD);
                row.addView(check);

                row.setTag(new TextView[]{title, sub, check});
            } else {
                row = (LinearLayout) convertView;
                TextView[] refs = (TextView[]) row.getTag();
                title = refs[0];
                sub = refs[1];
                check = refs[2];
            }
            Models.Playlist pl = visible.get(pos);
            boolean sel = selectedCombineIds.contains(pl.id);
            // Solid accent pill when selected, crisp outlined pill when unselected (Reference Image 1 Screen 4!)
            row.setBackground(sel
                ? pillSolid(theme.accent, 18)
                : pillOutlined(theme.card, theme.border, 18, 1.1f));
            title.setText(pl.name);
            title.setTextColor(sel ? theme.accentFg : theme.text);
            sub.setText(pl.tracks.size() + (pl.tracks.size() == 1 ? " canción" : " canciones"));
            sub.setTextColor(sel ? theme.accentFg : theme.muted);
            check.setText(sel ? "✓" : "");
            check.setTextColor(sel ? theme.accentFg : theme.muted);
            return row;
        }
    }

    private static final class PillRowHolder {
        final TextView title;
        final TextView subtitle;
        final TextView trailing;
        PillRowHolder(TextView title, TextView subtitle, TextView trailing) {
            this.title = title;
            this.subtitle = subtitle;
            this.trailing = trailing;
        }
    }

    private LinearLayout createPillRowView() {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setBackground(pillOutlined(theme.card, theme.border, 16, 1.1f));
        row.setPadding(dp(15), dp(10), dp(14), dp(10));

        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);

        TextView t1 = new TextView(this);
        t1.setTextColor(theme.text);
        t1.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        t1.setTypeface(Typeface.DEFAULT_BOLD);
        col.addView(t1);

        TextView t2 = new TextView(this);
        t2.setTextColor(theme.muted);
        t2.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        col.addView(t2);

        TextView tr = new TextView(this);
        tr.setTextColor(theme.accent);
        tr.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        tr.setTypeface(Typeface.DEFAULT_BOLD);
        tr.setPadding(dp(8), 0, 0, 0);

        row.addView(col, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        row.addView(tr, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        row.setTag(new PillRowHolder(t1, t2, tr));
        return row;
    }

    private final class TrackListAdapter extends BaseAdapter {
        @Override public int getCount() { return previewTracks.size(); }
        @Override public Models.Track getItem(int pos) { return previewTracks.get(pos); }
        @Override public long getItemId(int pos) { return pos; }

        @Override
        public View getView(int pos, View convertView, ViewGroup parent) {
            LinearLayout row = (convertView == null) ? createPillRowView() : (LinearLayout) convertView;
            PillRowHolder h = (PillRowHolder) row.getTag();
            Models.Track t = previewTracks.get(pos);
            h.title.setText((pos + 1) + ". " + t.name + (t.explicit ? " [E]" : ""));
            h.subtitle.setText(t.artistsDisplay() + (t.album.isEmpty() ? "" : " · " + t.album));
            h.trailing.setText(t.durationDisplay() + " ›");
            return row;
        }
    }

    private static final class RowItem {
        final String title;
        final String subtitle;
        final String trailing;
        final boolean accentHighlight;
        RowItem(String title, String subtitle, String trailing, boolean accentHighlight) {
            this.title = title;
            this.subtitle = subtitle;
            this.trailing = trailing;
            this.accentHighlight = accentHighlight;
        }
    }

    private final class LibraryAdapter extends BaseAdapter {
        private List<RowItem> rows = Collections.emptyList();

        void setResult(Models.QueryResult res) {
            List<RowItem> next = new ArrayList<>();
            if (!res.matches.isEmpty()) {
                for (Models.TrackMatch m : res.matches) {
                    String sub = m.track.artistsDisplay() + " · " + String.join(", ", m.playlists);
                    next.add(new RowItem(m.track.name, sub, m.track.durationDisplay(), false));
                }
            } else if (!res.artists.isEmpty()) {
                for (int i = 0; i < res.artists.size(); i++) {
                    Models.ArtistCount a = res.artists.get(i);
                    String sub = a.trackCount + (a.trackCount == 1 ? " canción" : " canciones");
                    next.add(new RowItem(a.artist, sub, "→", i == 0));
                }
            } else if (!res.playlists.isEmpty()) {
                for (int i = 0; i < res.playlists.size(); i++) {
                    Models.PlaylistCount p = res.playlists.get(i);
                    if (p.restricted && p.trackCount == 0) {
                        next.add(new RowItem(p.name, "Restringida por Spotify", "!", false));
                    } else {
                        String sub = p.trackCount + (p.trackCount == 1 ? " canción" : " canciones");
                        next.add(new RowItem(p.name, sub, "→", i == 0));
                    }
                }
            }
            rows = next;
            notifyDataSetChanged();
        }

        @Override public int getCount() { return rows.size(); }
        @Override public Object getItem(int position) { return rows.get(position); }
        @Override public long getItemId(int position) { return position; }

        @Override
        public View getView(int position, View convertView, ViewGroup parent) {
            LinearLayout row = (convertView == null) ? createPillRowView() : (LinearLayout) convertView;
            PillRowHolder h = (PillRowHolder) row.getTag();
            RowItem item = rows.get(position);
            if (item.accentHighlight) {
                row.setBackground(pillSolid(theme.accent, 16));
                h.title.setTextColor(theme.accentFg);
                h.subtitle.setTextColor(theme.accentFg);
                h.trailing.setTextColor(theme.accentFg);
            } else {
                row.setBackground(pillOutlined(theme.card, theme.border, 16, 1.1f));
                h.title.setTextColor(theme.text);
                h.subtitle.setTextColor(theme.muted);
                h.trailing.setTextColor(theme.accent);
            }
            h.title.setText(item.title);
            h.subtitle.setText(item.subtitle);
            h.trailing.setText(item.trailing);
            return row;
        }
    }
}
