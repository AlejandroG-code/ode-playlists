#!/usr/bin/env bash
set -euo pipefail

rm -f "$HOME/.local/bin/ode" \
      "$HOME/.local/share/applications/ode.desktop" \
      "$HOME/.local/share/icons/hicolor/512x512/apps/ode.png"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
fi
echo "Ode desinstalado del lanzador de aplicaciones."
