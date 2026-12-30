#!/usr/bin/env bash
# Compila dist/OdeSetup.exe directamente desde Linux usando el stub oficial 7zSD.sfx de 7-Zip.
# Requiere conexion a internet la primera vez para descargar el stub SFX oficial de 7-zip.org.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

CACHE_DIR="$HOME/.cache/ode-win-build"
SFX="$CACHE_DIR/7zSD.sfx"
mkdir -p "$CACHE_DIR" "$DIR/dist"

if [ ! -f "$SFX" ]; then
    echo "[1/3] Descargando stub oficial de instalador Windows (7zSD.sfx)..."
    TMP_ARC="$CACHE_DIR/lzma2301.7z"
    curl -fsSL -o "$TMP_ARC" "https://www.7-zip.org/a/lzma2301.7z"
    7z e -y -o"$CACHE_DIR" "$TMP_ARC" "bin/7zSD.sfx" >/dev/null
    rm -f "$TMP_ARC"
fi

echo "[2/3] Empaquetando Ode en archivo comprimido..."
PAYLOAD="$CACHE_DIR/ode_payload.7z"
rm -f "$PAYLOAD"
7z a -t7z -mx=9 "$PAYLOAD" lilt assets install_windows.bat uninstall_windows.bat LICENSE >/dev/null

echo "[3/3] Generando dist/OdeSetup.exe ..."
CFG="$CACHE_DIR/config.txt"
cat > "$CFG" <<'EOF'
;!@Install@!UTF-8!
Title="Instalador de Ode"
BeginPrompt="¿Deseas instalar Ode (letras animadas palabra por palabra)?"
RunProgram="install_windows.bat"
;!@InstallEnd@!
EOF

cat "$SFX" "$CFG" "$PAYLOAD" > "$DIR/dist/OdeSetup.exe"
rm -f "$PAYLOAD" "$CFG"
echo "Listo! Instalador Windows generado en: $DIR/dist/OdeSetup.exe"
