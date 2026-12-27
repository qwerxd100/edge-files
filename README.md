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

Results are saved beside the original and never over another file. Everything runs on your computer.
Only Organize moves your files. It refuses your home folder and code projects.

There are two versions.

## Without Monolith

One Python file, no build. Install what it needs, for example on Arch:

```bash
sudo pacman -S --needed gtk4 gtk4-layer-shell python-gobject python-cairo ffmpeg imagemagick 7zip ghostscript poppler tesseract tesseract-data-eng wl-clipboard
```

Then:

```bash
git clone https://github.com/qwerxd100/edge-files && cd edge-files && ./install.sh
```

This puts it in `~/.local/bin` and starts it with your desktop through a systemd user service. If your
compositor doesn't start `graphical-session.target`, run `edge-files` from its autostart instead.
`./install.sh remove` takes it away.

Without ffmpeg, Tesseract or another tool, only the actions that use it fail, and they say what's missing.
Text is read in the languages you have Tesseract data for.

Tested on niri. It should work on other compositors with layer shell (Hyprland, Sway, KDE Plasma).
GNOME has no layer shell, so there it opens as an ordinary window, without the edge and pinning.

## With Monolith

If you run the [Monolith](https://github.com/apolloKapa/monolith) shell, the patch adds a Files tool to its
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
