#!/bin/bash
# Build dist/rclone-report_<version>_all.deb and dist/rclone-report-<version>.tar.gz
#
#   MAINTAINER="Name <email>" HOMEPAGE="https://github.com/USER/rclone-report" packaging/build.sh
#
# Only writes inside this project (build/ and dist/). No maintainer scripts:
# installing/removing the package never touches home folders, starts no
# services and leaves nothing running.
set -euo pipefail
umask 022

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PKG=rclone-report
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ROOT/src/rclone_report/__init__.py")
MAINTAINER=${MAINTAINER:-"Nazmiddin <nazmiddin255@proton.me>"}
AUTHOR=${AUTHOR:-"Nazmiddin"}
HOMEPAGE=${HOMEPAGE:-"https://github.com/nazmiddin255/rclone-report"}
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-$(date -d "2026-12-04 00:00:00 UTC" +%s)}
DATE=$(date -u -d "@$SOURCE_DATE_EPOCH" +%Y-%m-%d)
RFC_DATE=$(date -u -R -d "@$SOURCE_DATE_EPOCH")

BUILD="$ROOT/build"
DIST="$ROOT/dist"
STAGE="$BUILD/deb"
rm -rf "$BUILD"
mkdir -p "$STAGE" "$DIST"

subst() {
  sed -e "s|@VERSION@|$VERSION|g" -e "s|@MAINTAINER@|$MAINTAINER|g" \
      -e "s|@AUTHOR@|$AUTHOR|g" -e "s|@HOMEPAGE@|$HOMEPAGE|g" \
      -e "s|@DATE@|$DATE|g" -e "s|@RFC_DATE@|$RFC_DATE|g" "$1"
}

# ---- files ---------------------------------------------------------------
install -D -m 0755 "$ROOT/packaging/rclone-report.sh" "$STAGE/usr/bin/$PKG"
for f in "$ROOT"/src/rclone_report/*.py; do
  install -D -m 0644 "$f" "$STAGE/usr/lib/python3/dist-packages/rclone_report/$(basename "$f")"
done
install -D -m 0644 "$ROOT/packaging/rclone-report.desktop" "$STAGE/usr/share/applications/$PKG.desktop"
for n in 48 64 128 256 512; do
  install -D -m 0644 "$ROOT/assets/icon/rclone-report-$n.png" \
    "$STAGE/usr/share/icons/hicolor/${n}x${n}/apps/$PKG.png"
done
mkdir -p "$STAGE/usr/share/man/man1" "$STAGE/usr/share/doc/$PKG"
subst "$ROOT/packaging/rclone-report.1.in" | gzip -9n > "$STAGE/usr/share/man/man1/$PKG.1.gz"
subst "$ROOT/packaging/copyright.in" > "$STAGE/usr/share/doc/$PKG/copyright"
subst "$ROOT/packaging/changelog.in" | gzip -9n > "$STAGE/usr/share/doc/$PKG/changelog.gz"
if [ -f "$ROOT/README.md" ]; then
  install -m 0644 "$ROOT/README.md" "$STAGE/usr/share/doc/$PKG/README.md"
else
  echo "note: README.md not written yet; not included" >&2
fi
chmod 0644 "$STAGE/usr/share/man/man1/$PKG.1.gz" "$STAGE"/usr/share/doc/$PKG/*

# ---- control -------------------------------------------------------------
mkdir -p "$STAGE/DEBIAN"
SIZE=$(du -sk --exclude=DEBIAN "$STAGE" | cut -f1)
subst "$ROOT/packaging/debian/control.in" | sed "s|@INSTALLED_SIZE@|$SIZE|" > "$STAGE/DEBIAN/control"
(cd "$STAGE" && find usr -type f -print0 | sort -z | xargs -0 md5sum) > "$STAGE/DEBIAN/md5sums"
chmod 0644 "$STAGE/DEBIAN/control" "$STAGE/DEBIAN/md5sums"
find "$STAGE" -type d -exec chmod 0755 {} +
find "$STAGE" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +

DEB="$DIST/${PKG}_${VERSION}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$STAGE" "$DEB" >/dev/null
echo "built $DEB"

# ---- tar.gz --------------------------------------------------------------
TNAME="$PKG-$VERSION"
T="$BUILD/tar/$TNAME"
mkdir -p "$T/src/rclone_report" "$T/assets/icon"
cp "$ROOT"/src/rclone_report/*.py "$T/src/rclone_report/"
cp "$ROOT"/assets/icon/*.png "$T/assets/icon/"
cp "$ROOT/packaging/rclone-report.desktop" "$T/"
subst "$ROOT/packaging/rclone-report.1.in" > "$T/rclone-report.1"
for f in README.md LICENSE CHANGELOG.md; do
  [ -f "$ROOT/$f" ] && cp "$ROOT/$f" "$T/"
done
cat > "$T/rclone-report" <<'EOF'
#!/bin/sh
# Run rclone-report straight from this folder (no install needed).
here=$(dirname "$(readlink -f "$0")")
py=python3
# The window needs python3-gi, which lives in the system Python.
[ -x /usr/bin/python3 ] && py=/usr/bin/python3
PYTHONPATH="$here/src${PYTHONPATH:+:$PYTHONPATH}" exec "$py" -m rclone_report "$@"
EOF
chmod 0755 "$T/rclone-report"
find "$T" -type f ! -name rclone-report -exec chmod 0644 {} +
TGZ="$DIST/$TNAME.tar.gz"
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$SOURCE_DATE_EPOCH" \
    -C "$BUILD/tar" -cf - "$TNAME" | gzip -9n > "$TGZ"
echo "built $TGZ"
