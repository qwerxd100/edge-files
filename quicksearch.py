# Quick access's mini browser: what was dragged to the edge, searched for in a small window there
# (arguments: SCREEN BACKGROUND BOX TEXT ACCENT QUERY)
import ctypes, json, re, subprocess, sys
from pathlib import Path
from urllib.parse import quote_plus
try: ctypes.CDLL("libgtk4-layer-shell.so.0")  # (before GTK loads libwayland)
except OSError: pass
import gi
from gi.repository import Gio, GLib
try:
    for n, v in ("Gtk", "4.0"), ("Gdk", "4.0"), ("WebKit", "6.0"): gi.require_version(n, v)
    from gi.repository import Gdk, Gtk, WebKit
except (ValueError, ImportError): WebKit = None  # (no web engine: your browser opens instead)
try:
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gtk4LayerShell as Layer
except (ValueError, ImportError): Layer = None

GOOGLE = "https://www.google.com/search?q={searchTerms}"
# (browsers built on Chromium keep their settings alike: the .desktop name's start, the folder in ~/.config or in the Flatpak's own)
BROWSERS = {"helium": "net.imput.helium", "google-chrome": "google-chrome", "chromium": "chromium", "brave": "BraveSoftware/Brave-Browser", "vivaldi": "vivaldi", "microsoft-edge": "microsoft-edge",
            "com.google.Chrome": "google-chrome", "org.chromium.Chromium": "chromium", "com.brave.Browser": "BraveSoftware/Brave-Browser", "com.vivaldi.Vivaldi": "vivaldi", "com.microsoft.Edge": "microsoft-edge"}
# (light unless told, whatever the system says. Google's phone page can't be told)
DARK = {"duckduckgo": "&kae=d"}

def engine():
    """the default browser's own search engine, as an address with {searchTerms} in it; Google when it can't be told"""
    try:
        name = subprocess.run(["xdg-settings", "get", "default-web-browser"], capture_output=True, text=True, timeout=3).stdout.strip().removesuffix(".desktop")
        # shortcut: Chromium's family only, Firefox keeps it compressed in search.json.mozlz4
        sub = next(v for k, v in BROWSERS.items() if name.startswith(k))
        d = next(d for d in (Path.home() / ".var/app" / name / "config" / sub, Path(GLib.get_user_config_dir()) / sub) if d.is_dir())
        profile = json.loads((d / "Local State").read_text()).get("profile", {}).get("last_used") or "Default"
        url = json.loads((d / profile / "Preferences").read_text())["default_search_provider_data"]["template_url_data"]["url"]
        url = re.sub(r"\{(?!searchTerms\})[^}]*\}", "", url.replace("{google:baseURL}", "https://www.google.com/"))
        if url.startswith(("https://", "http://")) and "{searchTerms}" in url: return url
    except (OSError, ValueError, KeyError, TypeError, StopIteration, subprocess.TimeoutExpired): pass
    return GOOGLE

def is_dark(scheme, bg):
    """the system's choice (1 dark, 2 light); none made: as the panel is"""
    return scheme == 1 or scheme != 2 and sum(int(bg[i:i + 2], 16) for i in (1, 3, 5)) < 384
# (a phone's page: made for a window this narrow)
PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1"

def address(q, url, dark):
    q = " ".join(q.split())
    if q.startswith(("https://", "http://")) and " " not in q: return q
    host = url.split("/")[2]
    return url.replace("{searchTerms}", quote_plus(q[:300])) + next((v for k, v in DARK.items() if dark and k in host.split(".")), "")

class App(Gtk.Application if WebKit else object):
    def __init__(self):
        super().__init__(application_id="monolith.QuickSearch", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.win = None

    def do_command_line(self, line):  # (one open already: it searches for the new one)
        screen, bg, box, text, accent, q = line.get_arguments()[1:7]
        if not self.win: self.build(screen, bg, box, text, accent)
        self.go(q)
        self.win.present()
        return 0

    def go(self, q):
        self.entry.set_text(" ".join(q.split())[:300])
        self.view.load_uri(address(q, engine(), self.dark))
        self.view.grab_focus()

    def build(self, screen, bg, box, text, accent):
        def scheme(v): self.dark = is_dark(v, bg); Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", self.dark)
        try:
            self.portal = Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION, 0, None, "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Settings", None)
            scheme(self.portal.call_sync("ReadOne", GLib.Variant("(ss)", ("org.freedesktop.appearance", "color-scheme")), 0, 1000, None).unpack()[0])
            self.portal.connect("g-signal", lambda _, sender, name, v: name == "SettingChanged" and v[:2] == ("org.freedesktop.appearance", "color-scheme") and scheme(v[2]))
        except GLib.Error: scheme(0)
        css = Gtk.CssProvider()
        css.load_from_string(f"""
            window {{ background: transparent; }}
            .card {{ background: {bg}; color: {text}; border-radius: 18px; padding: 10px; animation: out 180ms ease-out; }}
            @keyframes out {{ from {{ opacity: 0; transform: translateX(40px); }} }}
            .card entry {{ background: {box}; color: {text}; border: none; box-shadow: none; outline: none; border-radius: 12px; min-height: 36px; padding: 0 12px; }}
            .card button {{ background: transparent; color: {text}; border: none; box-shadow: none; border-radius: 12px; min-width: 36px; min-height: 36px; padding: 0; }}
            .card button:hover {{ background: {box}; }}
            .card button:disabled {{ opacity: 0.35; }}
            .card progressbar trough, .card progressbar progress {{ min-height: 2px; border: none; background: transparent; }}
            .card progressbar progress {{ background: {accent}; }}
            .page {{ border-radius: 12px; }}""")
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 700)
        monitors = list(Gdk.Display.get_default().get_monitors())
        monitor = next((m for m in monitors if m.get_connector() == screen), monitors[0])
        room = monitor.get_geometry()
        w = self.win = Gtk.ApplicationWindow(application=self, title="Search", default_width=min(480, room.width - 24), default_height=min(780, room.height - 120))
        if Layer and Layer.is_supported():  # (GNOME has none: an ordinary window)
            Layer.init_for_window(w)
            Layer.set_namespace(w, "monolith-quick-search")
            Layer.set_layer(w, Layer.Layer.OVERLAY)
            Layer.set_monitor(w, monitor)
            Layer.set_anchor(w, Layer.Edge.RIGHT, True)
            Layer.set_margin(w, Layer.Edge.RIGHT, 12)  # (the edge stays free for the next drag)
            Layer.set_keyboard_mode(w, Layer.KeyboardMode.ON_DEMAND)

        session = WebKit.NetworkSession.new_ephemeral()  # (nothing kept once it's closed)
        session.connect("download-started", lambda _, d: d.cancel())
        v = self.view = WebKit.WebView(network_session=session, vexpand=True, overflow=Gtk.Overflow.HIDDEN, css_classes=["page"])
        v.get_settings().set_enable_site_specific_quirks(False)  # (they'd call it a computer again on some sites, DuckDuckGo's too)
        v.get_settings().set_user_agent(PHONE)
        c = Gdk.RGBA(); c.parse(bg); v.set_background_color(c)
        # (a link that wants a new window opens in this one)
        def new_window(_, action): v.load_request(action.get_request())
        v.connect("create", new_window)

        def button(icon, tip, press):
            b = Gtk.Button(icon_name=icon + "-symbolic", tooltip_text=tip)
            b.connect("clicked", lambda _: press())
            return b
        self.entry = Gtk.Entry(hexpand=True)
        self.entry.connect("activate", lambda e: e.get_text().strip() and self.go(e.get_text()))
        back = button("go-previous", "Back", v.go_back)
        back.set_sensitive(False)
        def real():
            if v.get_uri(): Gio.AppInfo.launch_default_for_uri(v.get_uri(), None)
            w.close()
        head = Gtk.Box(spacing=6)
        for x in back, self.entry, button("web-browser", "Open in your browser", real), button("window-close", "Close", w.close): head.append(x)
        bar = Gtk.ProgressBar()
        v.connect("notify::estimated-load-progress", lambda *_: bar.set_fraction(v.get_estimated_load_progress() % 1))
        v.connect("load-changed", lambda *_: back.set_sensitive(v.can_go_back()))
        card = Gtk.Box(orientation=1, spacing=6, css_classes=["card"])
        for x in head, bar, v: card.append(x)
        w.set_child(card)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", lambda _, k, *a: k == Gdk.KEY_Escape and (w.close() or True))
        w.add_controller(keys)

if sys.argv[1:] == ["test"]:
    assert address(" a  b&c\n", "https://duckduckgo.com/?q={searchTerms}", True) == "https://duckduckgo.com/?q=a+b%26c&kae=d"
    assert address("a", GOOGLE, False) == "https://www.google.com/search?q=a" == address("a", GOOGLE, True)
    assert address("http://x.y/z", GOOGLE, True) == "http://x.y/z"
    assert [is_dark(s, b) for s, b in ((1, "#ffffff"), (2, "#000000"), (0, "#15181c"), (0, "#f4f4f4"))] == [True, False, True, False]
    print(engine())
elif not WebKit: Gio.AppInfo.launch_default_for_uri(address(sys.argv[6], engine(), False), None)
elif __name__ == "__main__": App().run(["quick-search", *sys.argv[1:]])
