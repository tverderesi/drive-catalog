# Native visual parity: Tk is the reference

**Replacement gate: fail until every required pair has zero differing pixels.**
The design-system kitchen sink and browser snapshots are development evidence;
they are not reference images and cannot pass this gate. Do not treat an
approved-looking browser capture or a color/font tolerance as an exception.

## Reference protocol

For each pair, run Tk and Tauri **natively on the same OS version and machine**
with the same display scale, theme/appearance, font settings, locale, and
client-area dimensions in physical pixels. Set the same catalog fixture,
selection, zoom, sort, scroll, dialog, focus, and mouse position; keep animation
and transient time stable. Capture the content region in both using the same
window geometry, and compare native chrome/menus as separate matched states.
Use generated fixtures only; never include a real drive or user's file data.
Save the exact app versions or commits and capture conditions next to each pair.
Do not rescale, blur, crop one side differently, or update the Tk reference to
make a failing Tauri render pass.

Start with the cover grid: empty, populated, selected cover, and expanded show
with an episode selected. Add File Info single and batch, the search/Ask
Catalog surface, preferences, focus/selection states, and platform menus
before approving replacement. Record Mac and Windows separately; browser CI
checks functionality but is not a substitute for these native captures.

## Run the strict comparison

From the prototype directory, with Pillow installed:

    python3 scripts/pixel_parity.py tk.png tauri.png --diff differing-pixels.png
    python3 -m unittest discover -s scripts -p test_pixel_parity.py -v

Exit 0 requires exactly the same decoded RGBA values at every coordinate.
A one-channel pixel difference or mismatched dimensions exits 1. An unreadable
or non-PNG input exits 2. Keep the Tk app and current release intact until
matched native reference pairs actually pass; no approved native parity
baseline is tracked yet.

## First paired run: Linux native cover grid

The branch-only `Tauri native visual parity` workflow opens the real Tk window
and a real GTK/WebKit Tauri window on the same Xvfb display. Both read the same
eight fictional titles, drive labels and canonical poster fixtures. The first
state is the populated unselected cover grid at 1108 × 710. Tauri waits for
fonts and local artwork before signalling readiness. Screenshot mismatch fails
this dedicated workflow; the artifact holds the two original PNGs, the diff
and the numeric report. This is Linux evidence only, not a Mac/Windows pass.
No distributable installer is built.
