# Catalog feature: fixture browsing

## Read this first

The user opens the desktop prototype (or the browser fixture) and can find and
inspect example media without mounting a drive. This slice does not scan,
modify, or connect to a real catalog. No paths or credentials cross the bridge.

| Boundary | Owner | Contract |
| --- | --- | --- |
| App entry → route → page | Composition | Mount the catalog provider and view |
| Fixture transport → service → entity | Shared transport and catalog service | Parse the bounded response before rendering |
| Search, sorting, media kind and selection | Catalog hook | Derive visible items from the same read-only inventory |
| UI controls and keyboard actions | Catalog sidebar, toolbar, results and inspector; shared primitives | Pass catalog callbacks to generic controls; no bridge calls in the UI |
| Desktop command | Rust command adapter | Return only embedded fictional entries; accept no parameters |

## Behavior and invariants

1. Loading resolves to validated results or an error with Retry. A malformed
   response cannot become UI state.
2. Search, filter, and sort project the catalog without changing its entries.
   An inspected item hidden by a filter also disappears from the inspector.
3. Arrow/Home/End move focus within covers without opening one. Enter activates
   the focused card. The Search / Ask Catalog palette searches the full fixture by title, creator, or drive, and accepts simple location questions in each app language. Choosing a result clears filters, brings the cover into focus, and opens its details. The generic input and focus behavior belong to the design system; no model or network is involved.
4. Local catalog metadata and media are never touched. Titles from fixture data
   remain authored content when the interface language changes.

## Verification

- `pnpm test`: malformed or duplicate entities; sorting and search without
  mutation. Design-system contrast is independently tested.
- `pnpm test:e2e`: the real React entry with browser fixtures, search/filter,
  grid navigation and selection, language switching, and keyboard command flow.
- `cargo test --manifest-path src-tauri/Cargo.toml`: embedded Rust fixture
  contract. Browser tests do not prove a native WebView launch or a production
  database read.

The page is composition only. The sidebar owns filtering, the toolbar owns
search/sort/language and command registration, results own rendering and
selection, and the inspector owns read-only details. Use shared variants,
standard utilities, and existing spacing/color defaults before adding a new
style. There is no feature stylesheet. The placeholder cover is available to
other views through the design system.
 
SQLite compatibility is test-only. Keep write paths, real libraries, releases,
and migration out of this slice.

## Inspector and selection

The persistent inspector docks to either side of the covers (right by default).
Hide/show and placement controls are in the toolbar. At desktop widths,
dragging the separator or using Left/Right and Home/End changes the width;
its range is 240–440 px and hiding it does not lose the chosen width or side.
Below the desktop breakpoint the panel stacks; the resize divider is not
offered when there is no horizontal boundary. File Info shows the selected
fixture entry. Copy, online lookup and Trash are disabled in the prototype;
these controls do not act on files. Browser tests drive the real toolbar,
separator and dialog.

## Fixture episodes: feature map and verification

The Rust fixture adapter emits path-free episode records; the service validates
them with Zod before they reach the UI. Season/episode pairs are unique within
a show. The entity projects a show onto the selected drive using the matching
episodes without mutating the inventory. The drive rail also includes drive labels
that appear only in saved episode records, so a disconnected drive can be
selected without scanning or accessing its files. An integration test injects a
path-free desktop response and verifies that the selected drive exposes only its
episode and that returning to All drives restores the full show. Both text search and Ask
Catalog derive drive matches from those same stored labels. Text search keeps
the explicit drive filter and does not narrow the matched show's episode list
on its own. Ask Catalog lists distinct saved drive labels, searches the full
fixture, clears filters, and focuses the full matched show. Neither path
checks a mount or reads a filesystem path. The catalog hook owns selection;
components render the inline season filter and read-only inspector. Expansion
follows the selected cover row. The episode panel is a keyed sibling of the
covers, so moving it to another row on resize keeps the current season,
episode, and keyboard focus. Collapse or a new season still clears episode
selection rather than showing stale data.

The browser test uses the actual cover grid to open a show, select a season,
open an episode, read its technical metadata, and collapse the row. A second
browser test changes the grid from four columns to five and back with an
episode focused, then confirms a fresh expansion starts at All seasons. The same
episode fixture seeds native Tk captures. No local media access or edits.

## Desktop gallery parity slice

The native 1108 × 710 reference uses 122 × 168 px posters, a white gallery
between separate rail and inspector surfaces, a single-line title, and a
scrolling results area below a pinned gallery heading. The React presentation
uses those same anchors without introducing placeholder actions or changing
selection, fixture data, artwork files, or the responsive narrow layout.
The stylesheet keeps distinct dark rail, inspector, footer, and divider
tokens; the default appearance still follows the system.

The matched Linux pair (run 49544689092) showed that both rows used the same
poster pixels in their interiors, but Tauri placed them 1 px too high and up
to 3 px too far right. Use a uniform 139 px desktop track and align both row
origins vertically. The browser test checks all eight origins and poster
dimensions at 1108 × 710, allowing Tk's 1 px horizontal track rounding. It
also checks full accessible titles, keyboard navigation, and independent
scrolling in a shorter window. It does not replace the strict Tk/Tauri
native pixel comparison. Differences in toolbar contents, available
categories, typography rendering, and native controls are still outside this
slice; this does not certify Tauri as a Tk replacement.

### Catalog list and cover view

The **View options** menu switches between the existing cover grid and a
read-only grouped list. The catalog hook owns the view for the current window;
the initial view is always Covers. Both views display the same validated,
sorted, drive-projected entries and share the inspector selection. The list
shows title, year, creator and saved drive labels, not file paths, sizes or
other values absent from the projection. Shows expand to their episode controls
in both views. The hook owns the season for the active show and drive scope,
so switching presentation does not reset the inline filter or inspector.

| Starting state | User action | Outcome |
| --- | --- | --- |
| Covers or list | Change view | Keep search, filters, sort, selected show, season, episode and inspector; make no catalog request |
| Expanded show | Change drive scope | Start at All seasons in the new scope and clear the episode selection |
| Expanded show | Change season | Keep the selected show and clear the old episode selection |
| List | Tab to a title, press Enter | Select the row and update its inspector, or toggle a show's episode panel |
| List | Search or filter to no results | Announce the same empty state and hide the unavailable selection |
| List | Select an Ask Catalog result | Clear conflicting filters, reveal the result, focus its title and expand a show |
| Selected row | Escape on its title | Clear selection without leaving the list |

The catalog browser suite tests the view switch, search/sort, keyboard
selection, inspector continuity, empty results, Ask Catalog focus, and the
localized table. It also checks that season 2 and its selected episode survive
a Covers → List → Covers round trip and reset when a different drive is
selected. This is not Tk per-file list parity or native verification.

### Organized view (fictional files)

**View options → Organized view** opens a per-file inventory distinct from the
grouped movie/show list. The five columns match Tk: category, saved drive
label, relative path, resolution and size. Column headers sort the displayed
records; the default groups by category, then drive and path. The rail filters
by category and saved drive label; search matches path or drive. Music and OS
artifacts are not included, matching Tk's Organized query. Unknown resolution
is not inferred from a filename.

| Starting state | User action | Outcome |
| --- | --- | --- |
| Covers or List | Open Organized view | Validate the separate fixture; leave the previous cover and inspector settings intact |
| Organized view | Filter, search or sort | Reproject cached files; never resolve a path, open a file or call the bridge again |
| Organized view | Invalid response or bridge failure | Show a retryable error, not an empty inventory |
| Organized view | Return to Covers/List | Restore the cover controls and inspector; the explicit search and drive scope remain shared |
| Organized view | Choose an Ask Catalog media result | Return to Covers to reveal the selected title; Ask Catalog continues to search media |

The read-only Tauri command accepts no path and returns only embedded fictional
records. The same fixture also drives the browser. There is no SQLite import,
mount discovery, file action or real catalog connection. Compare the fixture
against Tk's actual query with `python3 scripts/test_organized_inventory_fixture.py`
from this directory. Unit tests validate the payload and sorting; Playwright
checks filtering with networking disabled after fixture load and the view switch.
Neither verification changes the native visual gate or proves live catalog parity.

### Duplicate Review (fictional files)

View options opens a separate read-only review mode without changing the
default Covers layout. The parameter-free adapter returns an embedded fixture,
and the service validates bounded safe relative paths, unique file identity, and
saved Tk match keys/scores. The entity groups the full projection before testing
whether any one member matches the current path/drive, drive and category
filters. If a group matches, it shows every copy across the saved drives, even
when only one matches the query. The fixtures distinguish editions and episodes
with Tk's actual match keys. Resolution is an advisory comparison, never a file
action or a content-equivalence claim.

| State | Event | Outcome |
| --- | --- | --- |
| Covers/List | Open Duplicate Review | Leave cover and inspector state intact; load only the fictional projection |
| Review loaded | Change search, category or drive | Select full matching groups from cached rows, without calling the filesystem or the bridge |
| Review failed | Retry | Reload the bounded fixture; malformed responses never become partial matches |
| Review loaded | Return to Covers/List | Restore inspector controls; keep existing shared search and drive scope |

Run `python3 scripts/test_duplicate_inventory_fixture.py` to compare the
fixture with Tk's query. The unit and browser tests verify filtering, intentional
non-matches, advice, rejected paths, explicit retry, offline interaction and
translated headings. No database, remount, removal or native UI parity claim.
