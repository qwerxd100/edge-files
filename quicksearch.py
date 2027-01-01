# Quick access's mini browser: what was dragged to the edge, searched for in a small window there
# (arguments: SCREEN BACKGROUND BOX TEXT ACCENT. What to look for comes on stdin, up to its end: started while
# something is still dragged, it's ready by the time it's let go. Nothing came: it ends, never seen.
# "\x1ftranslate\x1f" before it: translated instead ("translate de": into that); "\x1fpicture\x1f": a picture's path, looked up by what's in it)
import base64, ctypes, json, os, re, shutil, subprocess, sys, threading
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlsplit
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
    import cairo
    gi.require_foreign("cairo", "Region")
except (ValueError, ImportError): Layer = None

GOOGLE = "https://www.google.com/search?q={searchTerms}"
# (browsers built on Chromium keep their settings alike: the .desktop name's start, the folder in ~/.config or in the Flatpak's own)
BROWSERS = {"helium": "net.imput.helium", "google-chrome": "google-chrome", "chromium": "chromium", "brave": "BraveSoftware/Brave-Browser", "vivaldi": "vivaldi", "microsoft-edge": "microsoft-edge",
            "com.google.Chrome": "google-chrome", "org.chromium.Chromium": "chromium", "com.brave.Browser": "BraveSoftware/Brave-Browser", "com.vivaldi.Vivaldi": "vivaldi", "com.microsoft.Edge": "microsoft-edge"}
# (light unless told, whatever the system says)
DARK = {"duckduckgo": "&kae=d"}
# (Google mostly sends a light page whatever it's told: turned dark here, pictures as they were)
NIGHT = """if (/^(www\\.|images\\.|translate\\.|lens\\.|consent\\.)?google\\.[a-z.]+$/.test(location.hostname)) {
    const s = document.createElement("style")
    s.textContent = `html { background: #fff; filter: invert(.88) hue-rotate(180deg) }
        img, video, canvas, iframe, [style*="background-image"] { filter: invert(1) hue-rotate(180deg) }
        [style*="background-image"] :is(img, video, canvas) { filter: none }`
    document.documentElement.append(s)
    addEventListener("DOMContentLoaded", () => {
        const c = getComputedStyle(document.body).backgroundColor.match(/[\\d.]+/g).map(Number)
        if (c[3] !== 0 && c[0] + c[1] + c[2] < 384) s.remove()
    })
}"""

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

# (the language picked on the translator's page the last time)
SPOKEN = Path(GLib.get_user_state_dir()) / "quick-search-language"

def translator(q, to=""):
    """the translator's page for `q`: into `to`, else the language picked there last, else the system's; what's in it already, into English"""
    try: to = to or SPOKEN.read_text().strip()
    except OSError: to = ""
    if not re.fullmatch(r"[a-zA-Z-]{2,10}", to):
        names = [os.environ.get(k, "")[:2] for k in ("LC_ALL", "LC_MESSAGES", "LANG", "LC_TIME", "LC_NUMERIC")]
        to = next((n for n in names if re.fullmatch("[a-z]{2}", n) and n != "en"), "en")
    if to in ("ru", "uk", "be", "bg", "sr", "mk") and 2 * len(re.findall("[\u0400-\u04ff]", q)) > len(re.findall(r"[^\W\d_]", q)): to = "en"
    return f"https://translate.google.com/?sl=auto&tl={to}&op=translate&text=" + quote_plus(q.strip()[:1500])

def lens(path):
    """a page that hands the picture (made small) to Google Lens"""
    try: b = subprocess.run([shutil.which("magick") or "convert", path + "[0]", "-auto-orient", "-background", "white", "-alpha", "remove", "-resize", "1000x1000>", "-strip", "-quality", "85", "jpg:-"], capture_output=True, timeout=20, check=True).stdout
    except (OSError, subprocess.SubprocessError): b = Path(path).read_bytes()
    return """<form method=post enctype=multipart/form-data action="https://lens.google.com/v3/upload"><input type=file name=encoded_image hidden></form><script>
        const d = new DataTransfer(), f = document.forms[0]
        d.items.add(new File([Uint8Array.from(atob("%s"), c => c.charCodeAt(0))], "a.jpg", {type: "image/jpeg"}))
        f[0].files = d.files; f.submit()</script>""" % base64.b64encode(b).decode()

class App(Gtk.Application if WebKit else object):
    def __init__(self):
        super().__init__(application_id="monolith.QuickSearch", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.win = self.view = None

    def do_command_line(self, line):  # (one open already: it searches for the new one)
        *look, q = line.get_arguments()[1:7]
        if not self.win: self.build(*look)
        if q: self.go(q); self.win.present()
        else: threading.Thread(target=lambda: GLib.idle_add(self.came, sys.stdin.read()), daemon=True).start()
        return 0

    def came(self, q):
        if q.strip(): self.go(q); self.win.present()
        elif not self.win.get_visible(): self.quit()

    def go(self, q):
        _, how, what = q.split("\x1f", 2) if q.startswith("\x1f") else ("", "", q)
        self.asked = ""
        self.entry.set_text(Path(what).name if how == "picture" else " ".join(what.split())[:300])
        if how == "picture":
            try: self.view.load_html(lens(what), "https://lens.google.com/")
            except OSError: pass
        elif how.startswith("translate"): self.asked = translator(what, how[10:]); self.view.load_uri(self.asked)
        else:
            at = address(what, self.engine, self.dark)
            self.light_up(at); self.view.load_uri(at)
        self.view.grab_focus()

    def light_up(self, uri):
        """pages are told the system's theme; Google always the dark one"""
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", self.dark or "google" in (urlsplit(uri or "").hostname or "").split("."))

    def build(self, screen, bg, box, text, accent):
        def scheme(v): self.dark = is_dark(v, bg); self.light_up(self.view.get_uri() if self.view else "")
        try:
            self.portal = Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION, 0, None, "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Settings", None)
            scheme(self.portal.call_sync("ReadOne", GLib.Variant("(ss)", ("org.freedesktop.appearance", "color-scheme")), 0, 1000, None).unpack()[0])
            self.portal.connect("g-signal", lambda _, sender, name, v: name == "SettingChanged" and v[:2] == ("org.freedesktop.appearance", "color-scheme") and scheme(v[2]))
        except GLib.Error: scheme(0)
        css = Gtk.CssProvider()
        css.load_from_string(f"""
            window {{ background: transparent; }}
            .card {{ background: {bg}; color: {text}; border-radius: 18px; padding: 10px; animation: in 260ms cubic-bezier(0.2, 0.9, 0.3, 1); }}
            @keyframes in {{ from {{ opacity: 0; transform: translateX(60px) scale(0.96); }} }}
            .card.leaving {{ animation: out 160ms cubic-bezier(0.4, 0, 1, 1) forwards; }}
            @keyframes out {{ to {{ opacity: 0; transform: translateX(60px) scale(0.96); }} }}
            .card button, .card entry, .grip {{ transition: 160ms ease-out; }}
            .card button:active {{ transform: scale(0.88); }}
            .card entry:focus-within {{ box-shadow: 0 0 0 2px alpha({accent}, 0.6); }}
            .grip:hover, .top:active .grip {{ background: alpha({text}, 0.6); min-width: 56px; }}
            .card progressbar {{ transition: opacity 300ms ease-out; }} .card progressbar.done {{ opacity: 0; }}
            .card entry {{ background: {box}; color: {text}; border: none; box-shadow: none; outline: none; border-radius: 12px; min-height: 36px; padding: 0 12px; }}
            .card button {{ background: transparent; color: {text}; border: none; box-shadow: none; border-radius: 12px; min-width: 36px; min-height: 36px; padding: 0; }}
            .card button:hover {{ background: {box}; }}
            .card button:disabled {{ opacity: 0.35; }}
            .card progressbar trough, .card progressbar progress {{ min-height: 2px; border: none; background: transparent; }}
            .card progressbar progress {{ background: {accent}; }}
            .grip {{ background: alpha({text}, 0.3); border-radius: 2px; min-width: 40px; min-height: 4px; }}
            .page {{ border-radius: 12px; }}""")
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 700)
        monitors = list(Gdk.Display.get_default().get_monitors())
        monitor = next((m for m in monitors if m.get_connector() == screen), monitors[0])
        room = monitor.get_geometry()
        cw, ch = min(480, room.width - 24), min(780, room.height - 120)
        w = self.win = Gtk.ApplicationWindow(application=self, title="Search", default_width=cw, default_height=ch)
        over = Layer and Layer.is_supported()  # (GNOME has none: an ordinary window)
        if over:  # (the whole screen, taking input on the card only: the pointer's place never jumps while it's moved)
            Layer.init_for_window(w)
            Layer.set_namespace(w, "monolith-quick-search")
            Layer.set_layer(w, Layer.Layer.OVERLAY)
            Layer.set_monitor(w, monitor)
            for e in "LEFT", "RIGHT", "TOP", "BOTTOM": Layer.set_anchor(w, getattr(Layer.Edge, e), True)
            Layer.set_exclusive_zone(w, -1)
            Layer.set_keyboard_mode(w, Layer.KeyboardMode.ON_DEMAND)

        session = WebKit.NetworkSession.new_ephemeral()  # (nothing kept once it's closed)
        session.connect("download-started", lambda _, d: d.cancel())
        v = self.view = WebKit.WebView(network_session=session, vexpand=True, overflow=Gtk.Overflow.HIDDEN, css_classes=["page"])
        v.get_settings().set_enable_site_specific_quirks(False)  # (they'd call it a computer again on some sites, DuckDuckGo's too)
        v.get_settings().set_user_agent(PHONE)
        v.get_user_content_manager().add_script(WebKit.UserScript.new(NIGHT, WebKit.UserContentInjectedFrames.TOP_FRAME, WebKit.UserScriptInjectionTime.START, None, None))
        c = Gdk.RGBA(); c.parse(bg); v.set_background_color(c)
        # (a link that wants a new window opens in this one)
        def new_window(_, action): v.load_request(action.get_request())
        v.connect("create", new_window)

        def button(icon, tip, press):
            b = Gtk.Button(icon_name=icon + "-symbolic", tooltip_text=tip)
            b.set_cursor_from_name("default")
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
        def loaded(*_):
            n = v.get_estimated_load_progress()
            bar.set_fraction(n)
            bar.remove_css_class("done") if v.is_loading() and n < 1 else bar.add_css_class("done")
        v.connect("notify::estimated-load-progress", loaded)
        v.connect("notify::is-loading", loaded)
        v.connect("load-changed", lambda *_: back.set_sensitive(v.can_go_back()))
        v.connect("load-changed", lambda *_: self.light_up(v.get_uri()))
        def spoken(*_):
            at = urlsplit(v.get_uri() or "")
            to = parse_qs(at.query).get("tl", [""])[0]
            if at.hostname != "translate.google.com" or not self.asked or not to or f"&tl={to}&" in self.asked: return
            try: SPOKEN.parent.mkdir(parents=True, exist_ok=True); SPOKEN.write_text(to)
            except OSError: pass
        v.connect("notify::uri", spoken)
        card = Gtk.Box(orientation=1, spacing=6, css_classes=["card"])
        top = Gtk.Box(orientation=1, spacing=8, css_classes=["top"])
        for x in Gtk.Box(halign=Gtk.Align.CENTER, css_classes=["grip"]), head: top.append(x)
        top.set_cursor_from_name("grab")
        for x in top if over else Gtk.WindowHandle(child=top), bar, v: card.append(x)
        if over: self.movable(card, v, cw, ch, room)
        else: w.set_child(card)
        def leave(*_):
            if card.has_css_class("leaving") or not Gtk.Settings.get_default().get_property("gtk-enable-animations"): return False
            card.add_css_class("leaving")
            GLib.timeout_add(160, w.destroy)
            return True
        w.connect("close-request", leave)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", lambda _, k, *a: k == Gdk.KEY_Escape and (w.close() or True))
        w.add_controller(keys)
        # (what takes long, done before it's asked for: the engine's name, the window's surface, the page's process)
        self.engine = engine()
        session.prefetch_dns(self.engine.split("/")[2])
        w.realize()
        v.evaluate_javascript("0", -1, None, None, None, None)

    def movable(self, card, page, cw, ch, room):
        """the card on the whole screen's surface, moved by its top"""
        fixed, at = Gtk.Fixed(), [room.width - cw - 12, (room.height - ch) // 2]  # (the edge stays free for the next drag)
        card.set_size_request(cw, ch)
        inner, card = card, Gtk.Box()  # (a widget's own size leaves its padding out)
        card.append(inner)
        fixed.put(card, *at)
        self.win.set_child(fixed)
        def region(*_): self.win.get_surface().set_input_region(cairo.Region(cairo.RectangleInt(*at, card.get_width(), card.get_height())))
        def begin(g, x, y):
            if at[0] <= x < at[0] + card.get_width() and at[1] <= y < at[1] + page.compute_bounds(card)[1].get_y(): self.start = tuple(at)
            else: g.set_state(Gtk.EventSequenceState.DENIED)
        def move(_, dx, dy):
            for i, d, most in (0, dx, room.width - card.get_width()), (1, dy, room.height - card.get_height()): at[i] = int(max(0, min(self.start[i] + d, most)))
            fixed.move(card, *at)
            region()
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", begin)
        drag.connect("drag-update", move)
        fixed.add_controller(drag)
        self.win.connect("map", lambda w: w.get_surface().connect_after("layout", region))

def taken():
    """a window is open already"""
    try: return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", ("monolith.QuickSearch",)), None, 0, 1000, None).unpack()[0]
    except GLib.Error: return False

if sys.argv[1:] == ["test"]:
    assert address(" a  b&c\n", "https://duckduckgo.com/?q={searchTerms}", True) == "https://duckduckgo.com/?q=a+b%26c&kae=d"
    assert address("a", GOOGLE, False) == "https://www.google.com/search?q=a" == address("a", GOOGLE, True)
    assert address("http://x.y/z", GOOGLE, True) == "http://x.y/z"
    assert [is_dark(s, b) for s, b in ((1, "#ffffff"), (2, "#000000"), (0, "#15181c"), (0, "#f4f4f4"))] == [True, False, True, False]
    SPOKEN = Path("/dev/null/none"); os.environ.update(LC_ALL="", LC_MESSAGES="", LANG="en_US.UTF-8", LC_TIME="uk_UA.UTF-8")
    assert "&tl=uk&op=translate&text=good+day%26" in translator("good day&") and "&tl=en&" in translator("добрый день ok")
    assert "&tl=zh-CN&" in translator("добрый день", "zh-CN") and "&tl=en&" in translator("добрый день", "ru")
    print(engine())
elif __name__ == "__main__":
    q = "" if WebKit and not taken() else sys.stdin.read()
    if WebKit and (q.strip() or not taken()): App().run(["quick-search", *sys.argv[1:6], q])
    elif q.startswith("\x1fpicture"): sys.exit("It needs WebKitGTK 6.0")
    elif q.startswith("\x1f"): Gio.AppInfo.launch_default_for_uri(translator(q.split("\x1f", 2)[2], q.split("\x1f", 2)[1][10:]), None)
    elif q.strip(): Gio.AppInfo.launch_default_for_uri(address(q, engine(), False), None)
