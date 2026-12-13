# Library screen checks

At a fixed 1108×710 client area, exercise the actual app with a synthetic library. Passing an earlier sketch uses its cover art for a comparison; the in-line episode layout intentionally differs from the original side-panel composition. The fixture
creates a temporary SQLite catalog; it never opens your real catalog or sends
data to another service.

On Linux, open a test X11 display and install Pillow and ImageMagick. Then:

```sh
python -m tests.screen_catalog --sketch /path/to/approved-design.png \
  --output /tmp/drive-catalog-screens --require-pixel-match
```

The harness captures the grouped view, a season change, descending sort, a
drive filter, a 900×550 window, an empty search, and a keyboard-selected episode. The episode checks also sample the rounded highlight and label colors, test multi-selection and its file menu, and resize the inspector between badge and technical-column modes. The native grid regression also scrolls through a larger library and checks incremental loading, keyboard navigation, and bounded artwork queries. It checks behavior before
capturing each state; the final JSON and heatmap compare all RGB pixels at
the sketch viewport. The X11 capture excludes the OS window frame. A strict
run exits nonzero for any mismatch. A successful behavior check is not a
successful visual match. Use the same operating system, rendering settings,
and fixture for repeatable comparisons.

## Cover-grid responsiveness

Cover mode keeps catalog entries for selection and file actions but creates no
hidden List rows. Missing-art posters start with the normal category placeholder.
A single worker generates up to four deterministic PNGs at a time; only Tk's
main thread attaches them. A new search, order or zoom invalidates old results,
and scrolling drops work waiting for offscreen cards. This does not change the
cover pixels, add disk caching, touch original files, or make network requests.

`tests.test_cover_scroll_screen` checks both view modes and holds the poster
worker while changing search results to prove the UI stays responsive. It also
checks that a completed batch cannot paint a card from an earlier search.

Large cover grids use a continuous scrollbar across all search results. Only
rows near the viewport have Tk widgets; scrolling away releases those widgets
and artwork, and returning recreates them from their catalog entries. An open
show’s episode panel reserves its own height in the scrollable layout. Small
collections retain their original layout.

`python -m unittest tests.test_deep_cover_scroll -v` checks a synthetic
2,000-file library on real Tk: scroll to the far end and back, keep the
physical grid bounded, and use keyboard selection and zoom with an inline
show panel. It does not read a real library or contact any service.
