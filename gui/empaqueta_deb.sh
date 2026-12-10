#!/bin/sh
# Builds gui/dist/ibgenp_<version>_all.deb: the app in /usr/lib/ibgenp, the
# launcher /usr/bin/ibgenp, the menu entry and the icons. It uses Debian's
# PySide6 and pyserial (python3-pyside6.*, python3-serial), so the package
# stays small and gets Debian's updates.
#
#   gui/empaqueta_deb.sh
#   sudo apt install ./gui/dist/ibgenp_<version>_all.deb
set -eu

here=$(cd "$(dirname "$0")" && pwd)
version=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$here/ibgenp/__init__.py")
[ -n "$version" ] || { echo "No version in ibgenp/__init__.py" >&2; exit 1; }
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
root="$stage/ibgenp_${version}_all"

mkdir -p "$root/DEBIAN" "$root/usr/lib/ibgenp/ibgenp/assets" "$root/usr/bin" \
         "$root/usr/share/applications" "$root/usr/share/doc/ibgenp"
cp "$here"/ibgenp/*.py "$root/usr/lib/ibgenp/ibgenp/"
cp "$here"/ibgenp/assets/* "$root/usr/lib/ibgenp/ibgenp/assets/"
cp "$here/ibgenp/assets/OFL.txt" "$root/usr/share/doc/ibgenp/OFL.txt"
cp "$here/../LICENSE" "$root/usr/share/doc/ibgenp/copyright"

# A small Python launcher rather than PYTHONPATH, which the build of an
# update (pio, another Python) would inherit.
cat > "$root/usr/bin/ibgenp" <<'EOF'
#!/usr/bin/python3
import sys
sys.path.insert(0, "/usr/lib/ibgenp")
from ibgenp.app import main
sys.exit(main())
EOF

cat > "$root/usr/share/applications/ibgenp.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=iBGenP
GenericName=Generador de pulsos
Comment=Maneja el generador de pulsos de banco por WiFi o por USB
Exec=ibgenp
Icon=ibgenp
Categories=Development;Electronics;
Terminal=false
StartupWMClass=ibgenp
EOF

# The icon in the usual sizes, scaled with Qt (already a dependency).
python3 - "$here/ibgenp/assets/ibgenp.png" "$root/usr/share/icons/hicolor" <<'EOF'
import os, sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
source, out = QImage(sys.argv[1]), sys.argv[2]
for size in (48, 64, 128, 256, 512):
    folder = os.path.join(out, f"{size}x{size}", "apps")
    os.makedirs(folder, exist_ok=True)
    image = source.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    assert image.save(os.path.join(folder, "ibgenp.png"))
EOF

size_kb=$(du -sk "$root/usr" | cut -f1)
cat > "$root/DEBIAN/control" <<EOF
Package: ibgenp
Version: $version
Section: electronics
Priority: optional
Architecture: all
Installed-Size: $size_kb
Depends: python3 (>= 3.11), python3-pyside6.qtcore (>= 6.5), python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-serial
Maintainer: Wajalot <Wajalot@users.noreply.github.com>
Homepage: https://github.com/Wajalot/generador_funciones
Description: iBGenP, app de escritorio del generador de pulsos de banco
 Maneja el generador de pulsos (ESP32 ideaspark) por WiFi o por USB:
 frecuencia, ciclo de trabajo, marcha y paro, ráfagas, el contador de
 la entrada, perfiles con la calculadora de caudalímetros y la
 actualización del firmware por WiFi.
EOF

find "$root" -type d -exec chmod 755 {} +
find "$root" -type f -exec chmod 644 {} +
chmod 755 "$root/usr/bin/ibgenp"
mkdir -p "$here/dist"
dpkg-deb --root-owner-group --build "$root" "$here/dist/" >/dev/null
echo "$here/dist/ibgenp_${version}_all.deb"
