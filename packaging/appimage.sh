#!/usr/bin/env bash
# Wrap the PyInstaller binary in MultiVoice-x86_64.AppImage.
#
#   packaging/appimage.sh dist/multivoice [output dir]
#
# The binary already carries Python, the speech libraries, ffmpeg and
# espeak-ng, so the AppImage only adds the launcher, the icon and the desktop
# entry. It runs the same binary, so it creates the 🎤 virtual microphone the
# same way. APPIMAGETOOL can point to an already downloaded appimagetool.
set -euo pipefail

BINARIO=${1:?usage: packaging/appimage.sh <multivoice binary> [output dir]}
SALIDA=${2:-dist}
RAIZ=$(cd "$(dirname "$0")/.." && pwd)
TOOL_VERSION=1.9.1
TOOL_SHA256=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0

[ -f "$BINARIO" ] || { echo "binary not found: $BINARIO" >&2; exit 1; }
TRABAJO=$(mktemp -d)
trap 'rm -rf "$TRABAJO"' EXIT
APPDIR="$TRABAJO/MultiVoice.AppDir"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/icons/hicolor/512x512/apps"

install -m 755 "$BINARIO" "$APPDIR/usr/bin/multivoice"
install -m 644 "$RAIZ/assets/icon.png" "$APPDIR/multivoice.png"
install -m 644 "$RAIZ/assets/icon.png" "$APPDIR/usr/share/icons/hicolor/512x512/apps/multivoice.png"
ln -s multivoice.png "$APPDIR/.DirIcon"

cat > "$APPDIR/multivoice.desktop" <<'EOF'
[Desktop Entry]
Name=MultiVoice
Comment=Speak through a virtual microphone
Exec=multivoice %U
Icon=multivoice
Terminal=false
Type=Application
Categories=AudioVideo;Audio;
EOF

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
# Pass every argument through, so `MultiVoice-x86_64.AppImage --decir "hi"`
# works like `multivoice --decir "hi"`.
HERE=$(dirname "$(readlink -f "$0")")
exec "$HERE/usr/bin/multivoice" "$@"
EOF
chmod 755 "$APPDIR/AppRun"

TOOL=${APPIMAGETOOL:-}
if [ -z "$TOOL" ]; then
    TOOL="$TRABAJO/appimagetool"
    curl -fsSL -o "$TOOL" \
        "https://github.com/AppImage/appimagetool/releases/download/$TOOL_VERSION/appimagetool-x86_64.AppImage"
    echo "$TOOL_SHA256  $TOOL" | sha256sum -c -
    chmod 755 "$TOOL"
fi

mkdir -p "$SALIDA"
# --appimage-extract-and-run: CI runners have no FUSE.
ARCH=x86_64 "$TOOL" --appimage-extract-and-run --no-appstream \
    "$APPDIR" "$SALIDA/MultiVoice-x86_64.AppImage"
ls -la "$SALIDA/MultiVoice-x86_64.AppImage"
