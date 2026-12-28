# edge-files

Drag a file to the right edge of the screen: a menu comes out, takes it, and does what you pick.
For Linux on Wayland.

![The menu with a video in it](screenshot.png)

- **Compress** pictures, videos, sound and PDFs
- **Make it fit** under 20 MB (Discord) or 18 MB (email)
- **Convert** between common picture, video and sound formats
- **Trim** a clip, take the sound out of it or remove the sound
- **Remove a background**, if it's one plain colour
- **Get the text** out of a picture or a PDF, copied and saved
- **Pin a picture** over your windows: drag to move, wheel to zoom, double-click to close
- **PDF and ZIP**: pictures to PDF, PDFs joined, anything packed
- **Organize a folder** into Pictures, Documents and so on, with undo

Drag selected text there instead, and a small browser opens with your default browser's search engine and
your system's dark or light theme. It can be moved by its top, and keeps nothing once it's closed.
A dragged link opens there as a page. A link to a picture (`.png`, `.jpg`, `.webp`...) is saved in Downloads
and held like a dropped file instead.

Results are saved beside the original and never over another file. Everything but the search and
getting a linked picture runs on your computer.
Only Organize moves your files. It refuses your home folder and code projects.

There are two versions.

## Without Monolith

Python, no build. Install what it needs, for example on Arch:

```bash
sudo pacman -S --needed gtk4 gtk4-layer-shell python-gobject python-cairo ffmpeg imagemagick 7zip ghostscript poppler tesseract tesseract-data-eng wl-clipboard webkitgtk-6.0 xdg-utils
```

Then:

```bash
git clone https://github.com/qwerxd100/edge-files && cd edge-files && ./install.sh
```

It needs GTK 4.12 or newer. This puts it in `~/.local/share/edge-files`, links it in `~/.local/bin` and
starts it with your desktop through a systemd user service. To update, `git pull` and run it again. If your compositor doesn't
start `graphical-session.target`, run `edge-files` from its autostart instead.
`./install.sh remove` takes it away.

Without ffmpeg, Tesseract or another tool, only the actions that use it fail, and they say what's missing.
Text is read in the languages you have Tesseract data for.

Without WebKitGTK, a search opens in your browser. The search engine is read from browsers built on Chromium
(Chrome, Chromium, Brave, Vivaldi, Edge, Helium, Flatpaks too); with others, Firefox included, it's Google.
Google's page stays light in a dark theme.

Tested on niri. On KWin (KDE Plasma) it was only checked that it starts, on two screens at 150 %, not dragging.
Hyprland and Sway have layer shell too, but weren't tried. GNOME has none, so there it opens as an ordinary
window, without the edge and pinning.

## With Monolith

If you run the [Monolith](https://github.com/apolloKapa/monolith) shell, the patch adds a Files tool and the search to its
own Quick access menu. It's made for Monolith 8.2.1 and needs Rust 1.94 or newer. Next to the `edge-files` folder:

```bash
git clone --branch v8.2.1 https://github.com/apolloKapa/monolith && cd monolith
git apply ../edge-files/monolith/files-tool.patch
cd monolith/native/bar && cargo build --release
cp ~/.local/bin/monolith-bar ~/.local/bin/monolith-bar.before-files
install -m755 target/release/monolith-bar ~/.local/bin/monolith-bar.new && mv ~/.local/bin/monolith-bar.new ~/.local/bin/monolith-bar
monolith restart
```

It also makes the wheel zoom Monolith's pinned pictures (see-through moved to a button). A Monolith update
replaces the program, so the patch has to be applied again. This isn't part of Monolith or endorsed by it.

Don't run both versions at once: they share the same edge.

## niri

niri scrolls the view when something is dragged to the edge. To stop that, in its config:

```kdl
gestures {
    dnd-edge-view-scroll { max-speed 0; }
}
```

## Tests

`python3 test.py` makes its own files and checks the work on them.

## Licence

AGPL-3.0, as Monolith's: the actions are ported from the patch, which builds on its code.
