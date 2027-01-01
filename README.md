# edge-files

Drag a file to the right edge of the screen: a menu comes out, takes it, and does what you pick.
For Linux on Wayland.

![The menu with a video in it](screenshot.png)

- **Compress** pictures, videos, sound and PDFs
- **Make it fit** under 20 MB (Discord) or 18 MB (email), on the graphics chip where there is one
- **Convert** between common picture, video and sound formats
- **Trim** a clip, take the sound out of it or remove the sound
- **Remove a background**: a plain colour at once, anything else with a model that runs on your computer
- **Get the text** out of a picture or a PDF, copied and saved
- **Pin a picture** over your windows: drag to move, wheel to zoom, double-click to close
- **PDF**: pictures, Word, Excel and PowerPoint files to PDF, PDFs joined, split, or turned into pictures
- **ZIP**: anything packed; ZIP, RAR, 7Z and TAR unpacked
- **Remove metadata** from photos and videos: where, when and with what they were taken
- **Make a video** of one picture and one song
- **Send to phone** through LocalSend
- **Find a picture online** with Google Lens, or open the QR code on it
- **Organize a folder** into Pictures, Documents and so on, with undo

The file held, and each result, can be dragged out of the menu into another window.

Drag selected text there instead, and a small browser opens with your default browser's search engine and
your system's dark or light theme. It can be moved by its top, and keeps nothing once it's closed.
Let the text go on **Translate** for Google Translate, or on **Make a QR code**. The language is your system's until you
pick another on the page.
A dragged link opens there as a page. A link to a picture or a video (`.png`, `.jpg`, `.mp4`...) is saved in Downloads
and held like a dropped file instead.

Results are saved beside the original and never over another file. Everything but the search, the translation
and getting a linked file runs on your computer. **Find it online sends the picture to Google**, only when you press it.
Only Organize moves your files. It refuses your home folder and code projects.

There are two versions: one of its own, and one inside [Monolith](https://github.com/apolloKapa/monolith)'s menu. Pick one, they share the same edge.

## Standalone

Python, no build. Install what it needs, for example on Arch:

```bash
sudo pacman -S --needed gtk4 gtk4-layer-shell python-gobject python-cairo ffmpeg imagemagick 7zip ghostscript poppler tesseract tesseract-data-eng wl-clipboard webkitgtk-6.0 xdg-utils zbar qrencode python-onnxruntime-cpu
```

Then:

```bash
git clone https://github.com/qwerxd100/edge-files && cd edge-files && ./install.sh
```

It needs GTK 4.12 or newer. This puts it in `~/.local/share/edge-files`, links it in `~/.local/bin` and
starts it with your desktop through a systemd user service, which also starts it again if it ever stops. To update, `git pull` and run it again. If your compositor doesn't
start `graphical-session.target`, run `edge-files` from its autostart instead.
`./install.sh remove` takes it away.

Without ffmpeg, Tesseract or another tool, only the actions that use it fail, and they say what's missing.
`python-onnxruntime-cpu` is for backgrounds that aren't one colour: the first one fetches the model (IS-Net from
[rembg](https://github.com/danielgatis/rembg), 179 MB). Send to phone shows up once LocalSend is installed.
Documents to PDF need LibreOffice (`libreoffice-fresh`).
Text is read in the languages you have Tesseract data for.

Without WebKitGTK, a search opens in your browser. The search engine is read from browsers built on Chromium
(Chrome, Chromium, Brave, Vivaldi, Edge, Helium, Flatpaks too); with others, Firefox included, it's Google.
Google's pages are always shown dark.

Tested on niri. On KWin (KDE Plasma) it was only checked that it starts, on two screens at 150 %, not dragging.
Hyprland and Sway have layer shell too, but weren't tried. GNOME has none, so there it opens as an ordinary
window, without the edge and pinning.

## Built into Monolith

If you run the [Monolith](https://github.com/apolloKapa/monolith) shell, Files and the search can sit in its own Quick
access menu, first in the row of tools. It needs git and Rust 1.94 or newer. It runs the background model itself, without onnxruntime.

```bash
git clone https://github.com/qwerxd100/edge-files && cd edge-files && ./monolith/keep.sh install
```

It builds your version of Monolith with the patch (a few minutes, a notification says when) and starts Monolith again.
A Monolith update replaces the program and Files with it: this notices, builds the new version and puts Files back.
Meanwhile, or if the patch doesn't fit a new version, the standalone menu takes over if you've installed it.
The patch is made for 8.2.6 and tried on 8.3.0. `./monolith/keep.sh remove` puts Monolith's own program back.
For a newer edge-files: `git pull`, then `remove` and `install` again.

There's a **Translate** tab in this one too: the whole screen in another language, each text where it stands, or the text you
copied. Pick from 35 languages. Google's translator gets the text, never the picture. Esc goes back.

While a game runs, Monolith keeps its Quick access menu away. To have it then too, though not over full-screen apps:
`monolith set quick.offInGameMode false`.

It also makes the wheel zoom Monolith's pinned pictures (see-through moved to a button). This isn't part of Monolith or endorsed by it.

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
