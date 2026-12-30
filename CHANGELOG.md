# Changelog — Ode & Ode Playlists (PC + Android)

Todos los cambios relevantes del proyecto (escritorio Linux/Windows y app Android) están documentados aquí.

---

## [1.7.0] — 2026-12-30

### Actualizaciones OTA instantáneas (fix caché)
- Corregido el problema donde las actualizaciones podían quedarse en la versión anterior por la caché de 5 minutos de `raw.githubusercontent.com` (`max-age=300`): ahora `AppUpdater` consulta el SHA del último commit en `api.github.com/repos/AlejandroG-code/ode-playlists/commits/main` y descarga tanto `android/version.json` como `dist/OdePlaylists.apk` usando ese commit inmutable + cabeceras `Cache-Control: no-cache`.

### Top Artistas + Autocompletado Predictivo en Android
- **Bolitas ordenadas por total de canciones en tus playlists (`LibraryQA.topArtistsByPlaylistSongs`):** ahora se muestran tus Top 15 artistas ordenados por la cantidad total de canciones entre todas tus playlists, indicando debajo de cada bolita cuántas canciones tienes de ese artista (ej. `200 canc.`).
- **Buscador predictivo con autocompletado en vivo (`SpotifyApi.searchArtistNames` + `LibraryQA.searchLocalArtists`):** al escribir, aparecen al instante sugerencias de tus playlists y resultados predichos en vivo del catálogo de Spotify; tocar cualquier resultado agrega automáticamente su bolita seleccionada a la fila superior (mantén presionada una bolita agregada para quitarla).

---

## [1.6.0] — 2026-12-30

### Estilos y Temas (PC y Android)
- Reemplazado el catálogo anterior por **35 temas exclusivos** sincronizados 1 a 1 entre PC (`lilt/ui_themes.py`) y Android (`UiThemes.java`):
  - **Oscuros (20):** Carbón Neón, Medianoche, Bosque Nocturno, Obsidiana, Brasa, Abismo, Vino Tinto, Synthwave, Grafito, Café Espresso, Aurora, Terminal, Nebulosa, Acero Azul, Oro Negro, Cereza Eléctrica, Musgo, Tinta China, Glaciar Nocturno, Ultravioleta.
  - **Claros (5):** Nieve, Papel, Menta Fresca, Cítrico, Cielo Abierto.
  - **Pastel suave (10):** Lavanda, Durazno, Salvia, Algodón de Azúcar, Brisa, Vainilla, Pistache, Coral Suave, Lila Niebla, Arena Rosada.
- Selector de temas agrupado por categoría (**Oscuros / Claros / Pastel suave**) en PC (submenús en `🎨 Tema`) y Android (vista previa con puntos de color primario y secundario).
- Tema por defecto actualizado a **Nebulosa** en PC y **Nieve** en Android.

### Documentación
- Agregado este archivo `CHANGELOG.md` y un apartado **Novedades (Changelog)** dentro de **Ajustes** en la app Android.

---

## [1.5.0] — 2026-12-30

### Rediseño UX ultra simple en Android
- **Pantalla Crear:** 6 tarjetas grandes de vibra en 2 columnas (`Chill`, `Energía`, `Enfoque`, `Nostalgia`, `Fiesta`, `Sorpréndeme`), fila de avatares circulares con tus artistas más escuchados, selector simple de estilo (`Mix / Deep Cuts / Estrenos`) y cantidad (`15 / 30 / 50 / 100`) y botón gigante `CREAR PLAYLIST`.
- **Gráfica real en Biblioteca:** reemplazadas las barras falsas por `PlaylistBarChartView`, una gráfica real de barras verticales con el conteo de canciones de tus 7 playlists más grandes + listado limpio con separadores finos.
- **Encabezado redondeado y Ajustes limpios:** banner superior con esquinas inferiores redondeadas y pantalla **Ajustes** con avatar centrado y filas limpias de configuración.
- **OTA 100% automático:** el repositorio `AlejandroG-code/ode-playlists` quedó preconfigurado internamente; ya no requiere ingresar ninguna URL o repo manualmente.

---

## [1.4.0] — 2026-12-30

### Rediseño de PC (Dashboard morado)
- Rediseñado `PlaylistStudioWindow` (`lilt/playlist_ui.py`) con barra superior global (buscador, píldora de estadísticas, selector de tema, sincronización y cuenta) y dashboard de 2 columnas:
  - Tarjeta principal *Hero* con generador y cuadrícula visual de **Tus Playlists**.
  - Panel derecho con **Top Artistas** (con acción rápida *Explorar*) y tarjeta de **Estadísticas** con gráfica de área curva (`_PurpleSparkline`).

### Android
- Rediseño inicial con barra inferior flotante y cambio de temas en vivo sin reiniciar la app.

---

## [1.3.0] — 2026-12-30

### Actualizaciones automáticas OTA (Android)
- Agregado `AppUpdater`, `UpdateCheckJobService` (`JobScheduler` cada 6 horas) y `ApkFileProvider` (read-only `ContentProvider` para instalar la APK descargada sin salir de la app).
- Notificación nativa de Android cuando existe una nueva versión en `android/version.json` o GitHub Releases.
- Script de publicación en 1 comando: `android/publish_update.sh`.

---

## [1.2.0] — 2026-12-30

### Ode Playlist Studio completo en Android
- Portado el motor de curación y operaciones de escritorio (`PlaylistEngine.java`):
  - **Descubrir:** semillas, modo Random, **Deep Cuts** (discografía completa) y **Estrenos 90d**.
  - **Combinar:** álgebra de conjuntos (**Unión**, **Intersección**, **Diferencia**), **Mezclar** y **Espaciar artistas** (*Smart Interleave*).
  - **Pegar Lista:** resolvedor de setlists/texto libre en Spotify.
  - **Mi Lista:** reserva para reemplazos instantáneos, acciones por canción y exportación **Nueva / Anexar / Sync (Diff)** con **Simulación (Dry-Run)**.
  - **Exclusiones, Filtro Explícito y Lista Negra** persistente.

---

## [1.1.0] — 2026-12-30

### Correcciones críticas en Android
- Migración de `SpotifyApi.java` a los endpoints actuales de Spotify Web API (`/v1/playlists/{id}/items`, `/v1/me/playlists`, lectura de campos `"item"` y `"track"`, y lectura opcional de **Canciones que te gustan** `/v1/me/tracks`).
- Aislamiento de errores `HTTP 403` por playlist (evita que una playlist editorial/ajena aborte toda la sincronización) + reintentos automáticos en `401` (refresh token) y `429`.
- Corrección de crash `NoSuchMethodError` en Android 8–12 al reemplazar `FileInputStream.readAllBytes()` (API 33+) por lectura compatible desde API 1.
- Soporte `WindowInsets` para evitar solapamiento edge-to-edge en Android 15 (API 35) y limpieza del `Intent` OAuth PKCE tras consumir el código.
