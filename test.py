#!/usr/bin/env python3
"""the work edge-files does, on files made here: python3 test.py"""
import subprocess, sys, tempfile, unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

here = Path(__file__).resolve().parent
sys_loader = SourceFileLoader("edge_files", str(here / "edge-files"))
sys.dont_write_bytecode = True
e = module_from_spec(spec_from_loader("edge_files", sys_loader)); sys_loader.exec_module(e)

def sh(*a): subprocess.run([str(x) for x in a], check=True, stdin=subprocess.DEVNULL)

class Work(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.d = Path(t.name) / "in"; self.d.mkdir()
        e.JOURNAL = Path(t.name) / "log.json"
    def do(self, work, *files):
        j = e.Job(list(files), "", work); j.go()
        self.assertEqual([x for x in self.d.iterdir() if x.name.startswith(".edge")], [])
        if j.state != "done": raise e.Failed(j.error)
        return j.out

    def test_qr_codes_there_and_back(self):
        t = "https://a.b/c?d=є&e=1"
        self.assertEqual(e.code_in(e.code_of(t)), t)
        with self.assertRaises(e.Failed): e.code_of("x" * 5000)
        sh("magick", "-size", "50x50", "xc:red", self.d / "a.png"); self.assertEqual(e.code_in(self.d / "a.png"), "")

    def test_background_by_model(self):
        """only where it can: onnxruntime installed and the model fetched already"""
        if not e.importlib.util.find_spec("onnxruntime") or e.size(Path(e.GLib.get_user_cache_dir()) / "edge-files/isnet.onnx") != e.MODEL_SIZE: self.skipTest("no model here")
        f = self.d / "a.png"
        sh("magick", "-size", "600x400", "gradient:skyblue-darkgreen", "-fill", "red", "-stroke", "black", "-draw", "circle 300,200 300,90", f)
        out = self.do(e.cutout, f)
        a = lambda at: float(subprocess.run(["magick", out, "-format", f"%[fx:p{{{at}}}.a]", "info:"], capture_output=True, text=True).stdout)
        self.assertGreater(a("300,200"), 0.9); self.assertLess(a("10,10"), 0.1)

    def test_percent_in_a_name(self):
        """names ImageMagick would read as something else"""
        d = self.d / "100% %d"; d.mkdir(); f = d / "a %03d%.png"
        sh("magick", "-size", "60x40", "xc:white", "-fill", "red", "-draw", "circle 30,20 30,5", self.d / "n.png"); (self.d / "n.png").rename(f)
        self.assertEqual([self.do(w, f).name for w in (e.cutout, e.pdf, e.convert("jpg"))], ["a %03d% (no background).png", "a %03d%.pdf", "a %03d%.jpg"])
        self.assertEqual(len(list(d.iterdir())), 4)
        self.assertEqual(e.thumb_of(f).get_width(), 80)

    def test_a_fetch_let_go_of(self):
        """it stops, and leaves nothing"""
        import http.server
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(s): s.send_response(200); s.send_header("Content-Type", "video/mp4"); s.end_headers(); s.wfile.write(b"x" * (3 << 20))
            def log_message(s, *a): pass
        s = http.server.HTTPServer(("127.0.0.1", 0), H); e.threading.Thread(target=s.serve_forever, daemon=True).start()
        was, e.GLib.get_user_special_dir = e.GLib.get_user_special_dir, lambda _: str(self.d)
        try:
            l = e.linked(f"http://127.0.0.1:{s.server_port}/a.mp4")
            self.assertIsNone(e.fetch(l, lambda n: False)); self.assertEqual(list(self.d.iterdir()), [])
            self.assertEqual([f.name for f in e.fetch(l)], ["a.mp4"])
        finally: e.GLib.get_user_special_dir = was; s.shutdown()

    def test_links(self):
        import http.server, threading
        sh("magick", "-size", "8x8", "xc:red", self.d / "real.webp"); (self.d / "page.png").write_text("<html>")
        class H(http.server.SimpleHTTPRequestHandler):
            def __init__(s, *a): super().__init__(*a, directory=str(self.d))
            def log_message(*a): pass
            def guess_type(s, p): return "text/html" if "page" in p else "image/webp"
        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        at, down = f"http://127.0.0.1:{s.server_port}/", self.d / "down"
        real, e.GLib = e.GLib, type("G", (), {"UserDirectory": e.GLib.UserDirectory, "get_user_special_dir": lambda *_: str(down)}); self.addCleanup(setattr, e, "GLib", real)
        (self.d / "a.png").write_bytes((self.d / "real.webp").read_bytes())
        l = e.linked(at + "a.png?ex=1&\n")
        self.assertEqual([p.name for p in e.fetch(l) + e.fetch(l)], ["a.webp", "a (2).webp"])
        self.assertIsNone(e.fetch(e.linked(at + "a.png\n" + at + "page.png"))); self.assertIsNone(e.fetch(e.linked(at + "gone.png")))
        self.assertEqual(sorted(p.name for p in down.iterdir()), ["a (2).webp", "a.webp"])
        self.assertEqual(e.linked("http://a.b/..%2F..%2Fx%20y.JPG#z")[0][1], "_.._x y")
        for t in "", "https://a.png", "https://a.b/c?f=x.png", "https://a.b/c.html", "file:///a/b.png", "see https://a.b/c.png", "https://a.b/1.png\nwords": self.assertEqual(e.linked(t), [], t)

    def test_organize_and_back(self):
        d = self.d; (d / "Pictures").mkdir()
        for n, t in {"a.png": "a", "b.PDF": "b", "c.xyz": "c", "same.png": "mine", "Pictures/same.png": "theirs", ".hid": "h", "d.part": "d"}.items(): (d / n).write_text(t)
        self.do(e.organize, d)
        for n in "Pictures/a.png", "Documents/b.PDF", "Other/c.xyz", "same.png", ".hid", "d.part": self.assertTrue((d / n).exists(), n)
        self.assertEqual((d / "Pictures/same.png").read_text(), "theirs")
        (d / "a.png").write_text("new")
        with self.assertRaises(e.Failed): self.do(e.undo, d)
        self.assertEqual((d / "a.png").read_text(), "new")
        (d / "a.png").unlink(); self.do(e.undo, d)
        self.assertEqual((d / "a.png").read_text(), "a")
        self.assertTrue((d / "c.xyz").exists() and not (d / "Other").exists())
        (d / ".git").mkdir(); self.assertEqual(e.plan(d), [])
        self.assertEqual(e.plan(Path.home()), [])

    def test_pictures(self):
        a, b = self.d / "my cat 100%.png", self.d / "dot.png"
        sh(e.MAGICK, "-size", "600x400", "plasma:fractal", a)
        sh(e.MAGICK, "-size", "200x200", "xc:#e0d8c0", "-fill", "red", "-draw", "circle 100,100 100,40", b)
        before = a.read_bytes()
        small = self.do(e.compress, a)
        self.assertEqual(small.name, "my cat 100% (small).webp"); self.assertLess(e.size(small), e.size(a))
        out = self.do(e.cutout, b)
        px = subprocess.check_output([e.MAGICK, str(out), "-format", "%w %h %[fx:p{2,2}.a] %[fx:p{100,100}.a]", "info:"], text=True)
        self.assertEqual(px.split(), ["200", "200", "0", "1"])
        for w, f in (e.cutout, out), (e.fit(e.DISCORD), a):
            with self.assertRaises(e.Failed): self.do(w, f)
        self.assertEqual(self.do(e.convert("jpg"), a).suffix, ".jpg")
        joined = self.do(e.pdf, a, b); self.do(e.pdf, joined, joined)
        self.assertEqual([self.do(e.pack, a, b).name for _ in "12"], ["Archive.zip", "Archive (2).zip"])
        self.assertEqual(a.read_bytes(), before)

    @unittest.skipUnless(e.shutil.which("tesseract"), "no tesseract")
    def test_text(self):
        t, e.shutil.which = self.d / "words.png", lambda x, w=e.shutil.which: None if x == "wl-copy" else w(x)
        sh(e.MAGICK, "-size", "600x120", "-background", "white", "-fill", "black", "-pointsize", "48", "-gravity", "center", "label:Hello world", t)
        self.assertIn("Hello world", self.do(e.text, t).read_text())

    def test_clips(self):
        f = self.d / "clip.mp4"
        sh("ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=406x720:rate=30:duration=14,noise=alls=60:allf=t", "-f", "lavfi", "-i", "sine=duration=14", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "6", "-pix_fmt", "yuv420p", "-c:a", "aac", f)
        self.assertGreater(e.size(f), 20_000_000)
        fit = self.do(e.fit(e.DISCORD), f)
        self.assertTrue(5_000_000 < e.size(fit) <= 20_000_000)
        cut = self.do(e.cut(2, 5), f); self.assertAlmostEqual(e.length(cut), 3, delta=0.2)
        kinds = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(self.do(e.mute, cut))], text=True)
        self.assertEqual(kinds.strip(), "video")
        for to in "mp3", "gif": self.do(e.convert(to), cut)

    def names(self, d): return sorted(p.name for p in d.iterdir())

    def test_archives(self):
        i, o = self.d / "in", self.d / "50% out"; (i / "deep").mkdir(parents=True); o.mkdir()
        for n in "a.txt", "b.txt", "deep/c.txt": (i / n).write_text(n)
        subprocess.run(f"""{e.ZIP} a -bso0 '../50% out/two.zip' a.txt b.txt && {e.ZIP} a -bso0 '../50% out/one.7z' a.txt && {e.ZIP} a -bso0 -psecret '../50% out/locked.zip' a.txt &&
            chmod 555 deep && tar -czf '../50% out/x:y.tar.gz' deep && tar -cf '../50% out/up.tar' -P ../in/a.txt b.txt; chmod 755 deep""", shell=True, cwd=i, check=True)
        un = lambda n: self.do(e.unpack, o / n).name
        self.assertEqual([un("two.zip"), un("two.zip"), un("one.7z"), un("one.7z"), un("x:y.tar.gz")], ["two", "two (2)", "a.txt", "a (2).txt", "deep"])
        self.assertEqual((o / "two/b.txt").read_text(), "b.txt")
        with self.assertRaisesRegex(e.Failed, "password"): un("locked.zip")
        try: un("up.tar")  # (a name that climbs out of the folder stays in it)
        except e.Failed: pass
        self.assertEqual((i / "a.txt").read_text(), "a.txt")
        (o / "bad.zip").write_text("no")
        with self.assertRaises(e.Failed): un("bad.zip")
        self.assertFalse([n for n in self.names(o) if n.startswith(".")])

    def test_documents_and_pages(self):
        d = self.d / "50% %d"; d.mkdir()
        sh(e.MAGICK, "-size", "200x300", "xc:red", "xc:blue", self.d / "two.pdf"); sh(e.MAGICK, "-size", "200x300", "xc:red", self.d / "one.pdf")
        for n in "two.pdf", "one.pdf": (self.d / n).rename(d / n)
        self.assertEqual(self.names(self.do(e.pages, d / "two.pdf")), ["two-1.png", "two-2.png"])
        self.assertEqual(self.names(self.do(e.split, d / "two.pdf")), ["page 001.pdf", "page 002.pdf"])
        self.assertEqual(self.do(e.pages, d / "one.pdf").name, "one-1.png")
        with self.assertRaisesRegex(e.Failed, "one page"): self.do(e.split, d / "one.pdf")
        if e.shutil.which("soffice"):
            (d / "letter.rtf").write_text(r"{\rtf1 Hello there}")
            p = self.do(e.office, d / "letter.rtf"); self.assertEqual(p.name, "letter.pdf")
            self.assertIn("Hello there", subprocess.check_output(["pdftotext", p, "-"], text=True))
        self.assertEqual(self.names(d)[0][0] != ".", True)

    def test_metadata_and_a_song(self):
        for n in "a.jpg", "a.png": sh(e.MAGICK, "-size", "301x201", "plasma:red-blue", "-set", "comment", "SECRET", self.d / n)
        sh("ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=10:duration=2", "-metadata", "title=SECRET", "-metadata", "location=+50.45+030.52/", "-pix_fmt", "yuv420p", self.d / "a.mp4")
        for n in "a.jpg", "a.png", "a.mp4":
            self.assertIn(b"SECRET", (self.d / n).read_bytes())
            b = self.do(e.clean, self.d / n).read_bytes()
            for t in b"SECRET", b"+50.45", b"date:": self.assertNotIn(t, b)
        sh("ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "sine=duration=3", self.d / "tune.mp3")
        v = self.do(e.song, self.d / "tune.mp3", self.d / "a.jpg"); self.assertEqual(v.name, "tune.mp4"); self.assertAlmostEqual(e.length(v), 3, delta=0.2)

    def test_stop(self):
        j = e.Job([self.d], "", lambda j: j.run("sleep", "20"))
        e.threading.Timer(0.3, j.stop).start(); j.go()
        self.assertEqual(j.state, "stopped")

    def test_zoom(self):
        z = e.Zoom(None, 200, 100); z.at(2, 150, 40)
        self.assertEqual(((150 - z.x) / z.z, (40 - z.y) / z.z), (150, 40))
        z.at(0.01, 199, 0); self.assertEqual((z.z, z.x, z.y), (1, 0, 0))

if __name__ == "__main__": unittest.main()
