#!/bin/sh
# install.sh: edge-files for this user, started with the desktop; install.sh remove: gone again
set -e
cd "$(dirname "$0")"
bin="$HOME/.local/bin/edge-files"; dir="$HOME/.local/share/edge-files"; unit="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/edge-files.service"
if [ "$1" = remove ]; then systemctl --user disable --now edge-files.service || true; rm -f "$bin" "$unit" "$dir/edge-files" "$dir/quicksearch.py"; rmdir "$dir" 2>/dev/null || true; systemctl --user daemon-reload; exit; fi
python3 -c 'import gi; gi.require_version("Gtk", "4.0")' || { echo "Needs GTK 4 and PyGObject: see README.md"; exit 1; }
install -Dm755 edge-files "$dir/edge-files"
install -Dm644 quicksearch.py "$dir/quicksearch.py"
mkdir -p "$HOME/.local/bin"
ln -sf "$dir/edge-files" "$bin"
install -Dm644 edge-files.service "$unit"
systemctl --user daemon-reload
systemctl --user enable edge-files.service
systemctl --user restart edge-files.service
echo "Done: move the pointer to the right edge of the screen, or drag a file there"
