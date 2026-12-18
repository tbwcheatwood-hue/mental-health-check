#!/usr/bin/env bash
# Install Mental Health Check for the current user.
# Writes only to the user's local application, command, icon, menu, and Desktop
# locations. No administrator rights, network access, or package installs.
set -euo pipefail

APP_ID="mental-health-check"
APP_NAME="Mental Health Check"
SCRIPT_DIR=$(CDPATH= cd -P -- "$(dirname -- "$0")" && pwd)
if [ -z "${HOME:-}" ]; then
    printf '%s: HOME is not set.\n' "$APP_NAME" >&2
    exit 1
fi
PREFIX=${PREFIX:-"$HOME/.local"}
case "$PREFIX" in
    "")
        printf '%s: invalid PREFIX: %s\n' "$APP_NAME" "$PREFIX" >&2
        exit 1
        ;;
    /*)
        ;;
    *)
        PREFIX="$(pwd -P)/$PREFIX"
        ;;
esac
case "$PREFIX" in
    "/" | "//")
        printf '%s: invalid PREFIX: %s\n' "$APP_NAME" "$PREFIX" >&2
        exit 1
        ;;
esac

DATA_DIR="$PREFIX/share/$APP_ID"
BIN_DIR="$PREFIX/bin"
APPS_DIR="$PREFIX/share/applications"
ICON_DIR="$PREFIX/share/icons/hicolor/scalable/apps"
BIN_PATH="$BIN_DIR/$APP_ID"
MENU_ENTRY="$APPS_DIR/$APP_ID.desktop"
ICON_PATH="$ICON_DIR/$APP_ID.svg"

DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || true)
if [ -z "$DESKTOP_DIR" ] || [ "$DESKTOP_DIR" = "$HOME" ]; then
    DESKTOP_DIR="$HOME/Desktop"
fi
DESKTOP_ENTRY="$DESKTOP_DIR/$APP_ID.desktop"

for required in \
    "$SCRIPT_DIR/run.sh" \
    "$SCRIPT_DIR/README.md" \
    "$SCRIPT_DIR/mental_health_check/__main__.py" \
    "$SCRIPT_DIR/mental_health_check/ui/__init__.py" \
    "$SCRIPT_DIR/mental_health_check/ui/app.py" \
    "$SCRIPT_DIR/mental_health_check/scales/catalog.py" \
    "$SCRIPT_DIR/mental_health_check/data/dsm_schemas.json" \
    "$SCRIPT_DIR/mental_health_check/data/cross_cutting.json" \
    "$SCRIPT_DIR/docs/SOURCES.md" \
    "$SCRIPT_DIR/docs/PRIVACY_REVIEW.md" \
    "$SCRIPT_DIR/packaging/$APP_ID.svg"
do
    if [ ! -f "$required" ]; then
        printf '%s: missing install file: %s\n' "$APP_NAME" "$required" >&2
        exit 1
    fi
done

umask 022
install -d -- "$DATA_DIR" "$BIN_DIR" "$APPS_DIR" "$ICON_DIR" "$DESKTOP_DIR"

# Replace only the app's own installed files so a reinstall leaves no stale code.
rm -rf -- "$DATA_DIR/mental_health_check" "$DATA_DIR/docs"
install -m 755 -- "$SCRIPT_DIR/run.sh" "$DATA_DIR/run.sh"
install -m 644 -- "$SCRIPT_DIR/README.md" "$DATA_DIR/README.md"
cp -R -- "$SCRIPT_DIR/mental_health_check" "$DATA_DIR/mental_health_check"
cp -R -- "$SCRIPT_DIR/docs" "$DATA_DIR/docs"
find "$DATA_DIR" -type d -name '__pycache__' -prune -exec rm -rf {} +
find "$DATA_DIR" -type f -name '*.py[co]' -delete
# Never ship a user manual PDF or attachment folder with the installed app.
find "$DATA_DIR" -type f -name '*.pdf' -delete
find "$DATA_DIR" -type d -name '.cloud-attachments' -prune -exec rm -rf {} +
chmod -R u=rwX,go=rX "$DATA_DIR"

install -m 644 -- "$SCRIPT_DIR/packaging/$APP_ID.svg" "$ICON_PATH"

{
    printf '#!/usr/bin/env bash\n'
    printf 'set -euo pipefail\n'
    printf 'exec %q "$@"\n' "$DATA_DIR/run.sh"
} > "$BIN_PATH"
chmod 755 -- "$BIN_PATH"

escape_exec() {
    printf '%s' "$1" | sed 's/%/%%/g; s/\\/\\\\/g; s/"/\\"/g; s/`/\\`/g; s/\$/\\$/g'
}
BIN_EXEC=$(escape_exec "$BIN_PATH")
DATA_DESKTOP=$(printf '%s' "$DATA_DIR" | sed 's/\\/\\\\/g')
ICON_DESKTOP=$(printf '%s' "$ICON_PATH" | sed 's/\\/\\\\/g')

cat > "$MENU_ENTRY" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=$APP_NAME
GenericName=Private Mental Health Screening
Comment=Private, offline screening, DSM-5-TR reference and clinician prep for adults
Exec="$BIN_EXEC"
Path=$DATA_DESKTOP
Icon=$ICON_DESKTOP
Terminal=false
Categories=Science;MedicalSoftware;
Keywords=mental health;depression;anxiety;screening;PHQ-2;GAD-2;PHQ-9;GAD-7;DSM-5;offline;privacy;
StartupNotify=true
EOF
chmod 644 -- "$MENU_ENTRY"

if command -v desktop-file-validate >/dev/null 2>&1; then
    desktop-file-validate "$MENU_ENTRY"
fi

install -m 755 -- "$MENU_ENTRY" "$DESKTOP_ENTRY"
if command -v gio >/dev/null 2>&1; then
    gio set "$DESKTOP_ENTRY" metadata::trusted true >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

printf '%s installed for the current user.\n' "$APP_NAME"
printf '  App files:     %s\n' "$DATA_DIR"
printf '  Command:       %s\n' "$BIN_PATH"
printf '  Desktop icon:  %s\n' "$DESKTOP_ENTRY"
printf '  App menu item: %s\n' "$MENU_ENTRY"
printf 'Open the desktop icon, find %s in the app menu, or run: %s\n' "$APP_NAME" "$BIN_PATH"
