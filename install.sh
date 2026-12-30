#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

BIN_DIR="$HOME/.local/bin"
APP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/512x512/apps"

mkdir -p "$BIN_DIR" "$APP_DIR" "$ICON_DIR"

# Remove previous Lilt launcher if present so there are no duplicates
rm -f "$BIN_DIR/lilt" "$APP_DIR/lilt.desktop" "$ICON_DIR/lilt.png"

# Generate icon if not present
if [ ! -f "$DIR/assets/ode.png" ]; then
    python3 -m lilt --generate-icon "$DIR/assets/ode.png" 512
fi
cp "$DIR/assets/ode.png" "$ICON_DIR/ode.png"

cat > "$BIN_DIR/ode" <<EOF
#!/usr/bin/env bash
cd "$DIR"
PY="$DIR/.venv/bin/python"
[ -x "\$PY" ] || PY="python3"
exec "\$PY" -m lilt "\$@"
EOF
chmod +x "$BIN_DIR/ode"

cat > "$APP_DIR/ode.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Ode
GenericName=Lyrics Player
Comment=Word-by-word animated lyrics player
Exec=$BIN_DIR/ode
Icon=$ICON_DIR/ode.png
Terminal=false
Categories=AudioVideo;Audio;Music;
Keywords=ode;lyrics;music;spotify;cider;mpris;karaoke;
StartupNotify=true
StartupWMClass=ode
Actions=island;fullscreen;demo;

[Desktop Action island]
Name=Abrir en Isla Flotante
Exec=$BIN_DIR/ode --island

[Desktop Action fullscreen]
Name=Abrir en Pantalla Completa
Exec=$BIN_DIR/ode --fullscreen

[Desktop Action demo]
Name=Modo Demo
Exec=$BIN_DIR/ode --demo
EOF
chmod +x "$APP_DIR/ode.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APP_DIR" 2>/dev/null || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
fi

echo "Ode instalado como aplicación de escritorio:"
echo "  Ejecutable: $BIN_DIR/ode"
echo "  Lanzador:   $APP_DIR/ode.desktop"
echo "  Icono:      $ICON_DIR/ode.png"
