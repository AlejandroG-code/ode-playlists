#!/usr/bin/env bash
set -euo pipefail

# Uso:
#   ./android/publish_update.sh <versionName> "<notas>" [--push]
# Ejemplo:
#   ./android/publish_update.sh 1.4.0 "Mejoras de velocidad y filtros" --push

if [[ $# -lt 1 ]]; then
  echo "Uso: $0 <versionName> [notas] [--push]"
  echo "Ejemplo: $0 1.4.0 \"Nuevas mejoras\" --push"
  exit 1
fi

VERSION_NAME="$1"
NOTES="${2:-Actualización de Ode Playlists}"
DO_PUSH="false"
for arg in "$@"; do
  if [[ "$arg" == "--push" ]]; then
    DO_PUSH="true"
  fi
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
MANIFEST="$SCRIPT_DIR/AndroidManifest.xml"
VERSION_JSON="$SCRIPT_DIR/version.json"

# 1. Leer versionCode actual y aumentarlo en +1
CURRENT_CODE="$(grep -oE 'android:versionCode="[0-9]+"' "$MANIFEST" | grep -oE '[0-9]+' | head -n1)"
NEXT_CODE=$((CURRENT_CODE + 1))

python3 - "$MANIFEST" "$NEXT_CODE" "$VERSION_NAME" <<'PY'
import re, sys, pathlib
p = pathlib.Path(sys.argv[1])
code = sys.argv[2]
ver = sys.argv[3]
text = p.read_text(encoding="utf-8")
text = re.sub(r'android:versionCode="\d+"', f'android:versionCode="{code}"', text, count=1)
text = re.sub(r'android:versionName="[^"]+"', f'android:versionName="{ver}"', text, count=1)
p.write_text(text, encoding="utf-8")
PY

echo "Actualizado AndroidManifest.xml -> versionName=$VERSION_NAME, versionCode=$NEXT_CODE"

# 2. Compilar y firmar APK con el mismo keystore
"$SCRIPT_DIR/build_apk.sh"

# 3. Detectar repo GitHub (si existe remote origin) para llenar apkUrl automáticamente
APK_URL=""
if git -C "$PROJECT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  REMOTE_URL="$(git -C "$PROJECT_DIR" remote get-url origin 2>/dev/null || true)"
  OWNER_REPO="$(python3 -c '
import re, sys
u = sys.argv[1].strip()
m = re.search(r"github\.com[:/]([^/]+/[^/.]+?)(?:\.git)?$", u)
print(m.group(1) if m else "")
' "$REMOTE_URL")"
  if [[ -n "$OWNER_REPO" ]]; then
    BRANCH="$(git -C "$PROJECT_DIR" rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)"
    APK_URL="https://raw.githubusercontent.com/${OWNER_REPO}/${BRANCH}/dist/OdePlaylists.apk"
  fi
fi

# 4. Escribir android/version.json
python3 - "$VERSION_JSON" "$NEXT_CODE" "$VERSION_NAME" "$APK_URL" "$NOTES" <<'PY'
import json, sys, pathlib
out = {
    "versionCode": int(sys.argv[2]),
    "versionName": sys.argv[3],
    "apkUrl": sys.argv[4],
    "notes": sys.argv[5],
}
pathlib.Path(sys.argv[1]).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY

echo "Generado $VERSION_JSON:"
cat "$VERSION_JSON"

if [[ "$DO_PUSH" == "true" ]]; then
  if git -C "$PROJECT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git -C "$PROJECT_DIR" add android/AndroidManifest.xml android/version.json dist/OdePlaylists.apk
    git -C "$PROJECT_DIR" commit -m "Release Android v${VERSION_NAME} (code ${NEXT_CODE})"
    git -C "$PROJECT_DIR" push
    echo "Publicado en GitHub. La app detectará v${VERSION_NAME} automáticamente."
  else
    echo "Aviso: $PROJECT_DIR aún no es un repo Git. Sube android/version.json y dist/OdePlaylists.apk a tu repo de GitHub."
  fi
fi
