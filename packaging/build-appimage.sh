#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
id=io.github.pedroooooooooooooooooooooo.ModoFilme
mkdir -p output AppDir/usr/lib/modo-filme
cp -a dist/modo-filme/. AppDir/usr/lib/modo-filme/
cp "packaging/$id.desktop" "AppDir/$id.desktop"
cp "packaging/$id.svg" "AppDir/$id.svg"
ln -sf "$id.svg" AppDir/.DirIcon
mkdir -p AppDir/usr/bin
ln -sf ../lib/modo-filme/modo-filme AppDir/usr/bin/modo-filme
cat > AppDir/AppRun <<'SH'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/modo-filme/modo-filme" "$@"
SH
chmod +x AppDir/AppRun
curl --fail --location --retry 3 -o /tmp/modo-filme-appimagetool https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage
chmod +x /tmp/modo-filme-appimagetool
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 /tmp/modo-filme-appimagetool AppDir output/ModoFilme-x86_64.AppImage
APPIMAGE_EXTRACT_AND_RUN=1 output/ModoFilme-x86_64.AppImage --self-test
