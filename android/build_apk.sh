#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
SDK_DIR="${ANDROID_HOME:-$HOME/Android/Sdk}"
BUILD_TOOLS="$SDK_DIR/build-tools/35.0.0"
PLATFORM_JAR="$SDK_DIR/platforms/android-35/android.jar"
JAVA_HOME="/usr/lib/jvm/java-17-openjdk"
export PATH="$JAVA_HOME/bin:$PATH"

BUILD_DIR="$SCRIPT_DIR/build"
OUT_DIR="$PROJECT_DIR/dist"
KEYSTORE="$BUILD_DIR/ode-debug.keystore"

rm -rf "$BUILD_DIR/gen" "$BUILD_DIR/obj" "$BUILD_DIR/res_compiled" "$BUILD_DIR/dex"
mkdir -p "$BUILD_DIR/gen" "$BUILD_DIR/obj" "$BUILD_DIR/res_compiled" "$BUILD_DIR/dex" "$OUT_DIR"

echo "[1/6] Compiling resources with aapt2..."
"$BUILD_TOOLS/aapt2" compile --dir "$SCRIPT_DIR/res" -o "$BUILD_DIR/res_compiled/res.zip"

echo "[2/6] Linking resources and generating R.java..."
"$BUILD_TOOLS/aapt2" link \
  -I "$PLATFORM_JAR" \
  --manifest "$SCRIPT_DIR/AndroidManifest.xml" \
  --java "$BUILD_DIR/gen" \
  -o "$BUILD_DIR/unaligned.apk" \
  "$BUILD_DIR/res_compiled/res.zip"

echo "[3/6] Compiling Java sources..."
mapfile -t JAVA_SOURCES < <(find "$SCRIPT_DIR/src" "$BUILD_DIR/gen" -name "*.java")
javac --release 11 -classpath "$PLATFORM_JAR" -d "$BUILD_DIR/obj" "${JAVA_SOURCES[@]}"

echo "[4/6] Converting classes to DEX with d8..."
mapfile -t CLASS_FILES < <(find "$BUILD_DIR/obj" -name "*.class")
"$BUILD_TOOLS/d8" --lib "$PLATFORM_JAR" --min-api 26 --output "$BUILD_DIR/dex" "${CLASS_FILES[@]}"

echo "[5/6] Packaging classes.dex and aligning APK..."
python3 -c 'import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "a", compression=zipfile.ZIP_DEFLATED) as zf:
    zf.write(sys.argv[2], "classes.dex")' "$BUILD_DIR/unaligned.apk" "$BUILD_DIR/dex/classes.dex"
"$BUILD_TOOLS/zipalign" -f -p 4 "$BUILD_DIR/unaligned.apk" "$BUILD_DIR/aligned.apk"

echo "[6/6] Signing APK..."
if [[ ! -f "$KEYSTORE" ]]; then
  keytool -genkeypair -v -keystore "$KEYSTORE" \
    -alias ode -keyalg RSA -keysize 2048 -validity 10000 \
    -storepass android -keypass android \
    -dname "CN=Ode Playlists,O=Ode,C=MX" >/dev/null 2>&1
fi

FINAL_APK="$OUT_DIR/OdePlaylists.apk"
"$BUILD_TOOLS/apksigner" sign \
  --ks "$KEYSTORE" \
  --ks-pass pass:android \
  --key-pass pass:android \
  --out "$FINAL_APK" \
  "$BUILD_DIR/aligned.apk"

"$BUILD_TOOLS/apksigner" verify "$FINAL_APK"
ls -lh "$FINAL_APK"
echo "APK built successfully: $FINAL_APK"
