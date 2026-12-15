#!/bin/sh
# Install AI Profile Hub @VERSION@ for the current user, or remove it with --uninstall.
# Used by the tar.gz package (app/ beside this script) and inside the AppImage (APPIMAGE is set).
# Nothing here needs root. Profile data in ~/.local/share/ai-profile-hub is never touched.
set -eu

APP_ID=ai-profile-hub
NAME="AI Profile Hub"
MARKER="X-AI-Profile-Hub-Installer=user"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
prefix="$HOME/.local/lib/$APP_ID"
bindir="$HOME/.local/bin"
menu="$data/applications/$APP_ID.desktop"
icon="$data/icons/hicolor/scalable/apps/$APP_ID.svg"
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)

desktop_dir() {
  dir=""
  if command -v xdg-user-dir >/dev/null 2>&1; then
    dir=$(xdg-user-dir DESKTOP 2>/dev/null || true)
  fi
  if [ -z "$dir" ] || [ "$dir" = "$HOME" ]; then
    dir="$HOME/Desktop"
  fi
  printf '%s\n' "$dir"
}

link="$(desktop_dir)/$APP_ID.desktop"

ours() {
  [ -f "$1" ] && grep -qx "$MARKER" "$1"
}

# Quoting rules first, then the string escape of the Desktop Entry spec: a literal \ becomes \\\\ and $ becomes \\$.
exec_escape() {
  printf '%s' "$1" | sed -e 's/[\\"`$]/\\&/g' -e 's/\\/\\\\/g' -e 's/%/%%/g'
}

write_entry() {
  mkdir -p "$(dirname -- "$1")"
  cat > "$1" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=$NAME
Comment=Save and reopen work and personal profiles for AI clients
Exec="$(exec_escape "$2")"
Icon=$APP_ID
Terminal=false
Categories=Utility;
$MARKER
EOF
}

refresh_menu() {
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q "$data/applications" 2>/dev/null || true
  fi
}

install_app() {
  staging="$prefix.new"
  rm -rf "$staging"
  mkdir -p "$staging"
  if [ -n "${APPIMAGE:-}" ]; then
    cp "$APPIMAGE" "$staging/$APP_ID.AppImage"
    chmod 755 "$staging/$APP_ID.AppImage"
    target="$prefix/$APP_ID.AppImage"
  elif [ -x "$here/app/$APP_ID" ]; then
    cp -R "$here/app/." "$staging/"
    target="$prefix/$APP_ID"
  else
    rm -rf "$staging"
    echo "No application found beside $0." >&2
    exit 1
  fi
  cp "$here/install.sh" "$staging/install.sh"
  cp "$here/$APP_ID.svg" "$staging/$APP_ID.svg"
  chmod 755 "$staging/install.sh"
  rm -rf "$prefix"
  mv "$staging" "$prefix"
  mkdir -p "$bindir" "$(dirname -- "$icon")"
  cp "$prefix/$APP_ID.svg" "$icon"
  if [ -L "$bindir/$APP_ID" ] || [ ! -e "$bindir/$APP_ID" ]; then
    ln -sfn "$target" "$bindir/$APP_ID"
  else
    echo "Kept the existing $bindir/$APP_ID; start Hub from the menu or $target."
  fi
  write_entry "$menu" "$target"
  refresh_menu
  if [ -d "$(dirname -- "$link")" ]; then
    if [ ! -e "$link" ] || ours "$link"; then
      write_entry "$link" "$target"
      chmod 755 "$link"
      # GNOME launches a desktop file only once it is marked trusted.
      gio set "$link" metadata::trusted true >/dev/null 2>&1 || true
      echo "Desktop shortcut: $link"
    else
      echo "Kept the existing $link; no desktop shortcut was added."
    fi
  fi
  echo "$NAME installed in $prefix. Remove it with: $prefix/install.sh --uninstall"
}

uninstall_app() {
  if ours "$link"; then rm -f "$link"; fi
  if ours "$menu"; then rm -f "$menu"; fi
  if [ -L "$bindir/$APP_ID" ]; then
    case "$(readlink "$bindir/$APP_ID")" in
      "$prefix"/*) rm -f "$bindir/$APP_ID" ;;
    esac
  fi
  rm -f "$icon"
  refresh_menu
  rm -rf "$prefix"
  echo "$NAME removed. Profiles in $data/$APP_ID were kept."
}

case "${1:-}" in
  ""|--install) install_app ;;
  --uninstall) uninstall_app ;;
  *) echo "Usage: $0 [--install|--uninstall]" >&2; exit 2 ;;
esac
