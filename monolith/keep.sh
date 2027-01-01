#!/bin/sh
# Keeps the Files tool in Monolith's own menu. A Monolith update replaces its program: this builds the same
# version again with the patch and puts it back. Until then, or if it can't, the standalone menu takes over.
#   keep.sh install   built in, and kept there          keep.sh remove   Monolith's own program again
#   keep.sh           look once (what systemd runs)
set -u
here="$(cd "$(dirname "$0")" && pwd)"
bin="$HOME/.local/bin/monolith-bar"; ver="$HOME/.local/share/monolith/version.txt"
home="$HOME/.local/share/edge-files/monolith"; src="$HOME/.cache/edge-files/monolith"
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$HOME/.cache/monolith-target}" CARGO_PROFILE_RELEASE_LTO=off CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16
PATH="$HOME/.cargo/bin:$HOME/.local/bin:$PATH"

has() { grep -aq 'danielgatis/rembg' "$1"; } # (only the patch has it)
state() { cat "$ver" 2>/dev/null; cksum < "$bin" 2>/dev/null; }
tell() { echo "$1. ${2:-}"; notify-send -a "Files menu" "$1" "${2:-}" 2>/dev/null || true; }
alone() { systemctl --user "$1" edge-files.service 2>/dev/null || true; }

put() { # FILE: in place of the program, and Monolith started again with it
    install -m755 "$1" "$bin.new" && mv "$bin.new" "$bin" || return 1
    # (KDE's kded6 takes the tray while Monolith is away: kept for it meanwhile)
    if pgrep -x kded6 >/dev/null; then
        python3 -c 'from gi.repository import Gio,GLib
l=GLib.MainLoop();f=Gio.BusNameOwnerFlags
Gio.bus_own_name(Gio.BusType.SESSION,"org.kde.StatusNotifierWatcher",f.ALLOW_REPLACEMENT|f.REPLACE,None,None,lambda *_:l.quit())
GLib.timeout_add_seconds(20,l.quit);l.run()' & sleep 1
    fi
    # (a scope of its own: it has to outlive this service)
    systemd-run --user --scope --collect --quiet monolith restart >/dev/null 2>&1
}

build() { # the installed version with the patch: printed is the program
    v="v$(xargs < "$ver")"
    command -v cargo >/dev/null || { echo "Rust (cargo) isn't installed" >&2; return 1; }
    [ -d "$src/.git" ] || git clone -q --depth 1 --branch "$v" https://github.com/apolloKapa/monolith "$src" >&2 || return 1
    cd "$src" || return 1
    git rev-parse -q --verify "refs/tags/$v" >/dev/null || git fetch -q --depth 1 origin tag "$v" >&2 || return 1
    # (what the patch was made for, so that it can be fitted to a newer version)
    base="$(xargs < "$here/made-for")"
    git rev-parse -q --verify "refs/tags/$base" >/dev/null || git fetch -q --depth 1 origin tag "$base" >&2 || return 1
    git checkout -qf --detach "$v" >&2 && git clean -fdq monolith/native/bar/src && git apply --3way "$here/files-tool.patch" >&2 || { echo "the patch doesn't fit $v" >&2; return 1; }
    cd monolith/native/bar && nice -n 19 cargo build --release --locked >&2 && has "$CARGO_TARGET_DIR/release/monolith-bar" && echo "$CARGO_TARGET_DIR/release/monolith-bar"
}

look() {
    [ -x "$bin" ] || { alone start; return 0; }
    # (an update still going on: until it has settled)
    now="$(state)"; while sleep "${SETTLE:-15}"; was="$now"; now="$(state)"; [ "$was" != "$now" ]; do :; done
    if has "$bin"; then alone stop; return 0; fi
    alone start
    tell "Monolith was updated" "Putting Files back into its menu, a few minutes"
    if new="$(build)" && [ "$(state)" = "$now" ]; then
        cp "$bin" "$home/monolith-bar.own"
        put "$new" && alone stop && tell "Files is back in Monolith's menu"
    elif [ "$(state)" != "$now" ]; then look
    else tell "Files couldn't be built into this Monolith" "The separate menu on the right edge does the same meanwhile"; fi
}

case "${1:-look}" in
look) look ;;
install)
    mkdir -p "$home" "$units"
    [ "$here" = "$home" ] || cp "$here/keep.sh" "$here/files-tool.patch" "$here/made-for" "$home/"
    cat > "$units/edge-files-keep.service" <<'U'
[Unit]
Description=Files kept in Monolith's menu
After=graphical-session.target

[Service]
Type=oneshot
ExecStart=%h/.local/share/edge-files/monolith/keep.sh

[Install]
WantedBy=graphical-session.target
U
    cat > "$units/edge-files-keep.path" <<'U'
[Unit]
Description=Monolith's program watched for updates

[Path]
PathChanged=%h/.local/bin/monolith-bar

[Install]
WantedBy=default.target
U
    systemctl --user daemon-reload
    systemctl --user disable edge-files.service 2>/dev/null
    systemctl --user enable edge-files-keep.service
    systemctl --user enable --now edge-files-keep.path
    systemctl --user start --no-block edge-files-keep.service
    echo "Done: Files comes into Monolith's menu in a few minutes, a notification says when" ;;
remove)
    systemctl --user disable --now edge-files-keep.path edge-files-keep.service
    rm -f "$units/edge-files-keep.path" "$units/edge-files-keep.service"; systemctl --user daemon-reload
    [ -f "$home/monolith-bar.own" ] && has "$bin" && put "$home/monolith-bar.own"
    rm -f "$home/monolith-bar.own" "$home/keep.sh" "$home/files-tool.patch" "$home/made-for" ;;
*) sed -n 2,6p "$0"; exit 1 ;;
esac
