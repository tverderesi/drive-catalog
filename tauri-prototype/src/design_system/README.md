# Drive Catalog design system

The design system belongs to the desktop application, not the catalog feature.
It is safe to render without the local catalog, Rust bridge, account data, or
providers. The direction is the approved iTunes-style sketch: light window
chrome, quiet blue selection, and readable controls that do not compete with
the cover art. It is a starting system, not a visual-parity claim.

- **Foundations**: `theme.css` owns semantic surface, text, border, accent, focus,
  radius and motion tokens. Tailwind's spacing scale supplies layout rhythm
  (4 px base) and typographic utilities; the app uses the system font. Add a
  semantic token before putting recurring colors or radii in features.
- **Primitives**: vendored shadcn/ui Badge and Card, plus Drive control styling. Input and
  Label use Tessellate with existing Drive classes and slots. Button uses the
  unstyled Tessellate control and keeps its
  Drive variants, sizes and slotted triggers. The Native Select adapter
  composes `@tverderesi/tessellate/select` with the app’s existing frame, chevron
  and option styles. Keep focus visible
  for keyboard use and give interactive controls an accessible name. Use the
  native select for simple lists.
- **Composition**: feature components express layout with standard Tailwind utilities; they do not own stylesheets. Shared variants and tokens take precedence over one-off customization.
  The design system cannot import a feature or transport adapter. Primitive
  APIs carry presentation variants, never scanning or catalog state.
- **Review**: dev-only `/design-system` is a sectioned kitchen sink of every shared primitive and its states.
  Verify keyboard focus and disabled behavior there, and use the catalog
  browser test to protect feature composition and language switching.
- **License and source**: New York v4 from the official shadcn registry; the
  [license](../../licenses/shadcn-ui.txt) travels with the vendor files.

Follow up with a screenshot baseline from the approved sketch and native
WebView review before treating these tokens as final.

Modal Dialog, Dropdown Menu and Tabs use Tessellate's unstyled Radix parts
while Drive retains the portal placement, styles, icons and labels. The searchable
Command Palette still uses cmdk with the same Radix Dialog implementation. Keep
command registration and side effects at the feature boundary. The palette owns
shortcut detection, command filtering, initial focus, Escape, and restoring
focus; the caller speaks catalog language and supplies the callbacks.

For a visual grid of buttons, `@tverderesi/tessellate/keyboard-grid` adds arrows
and Home/End while
preserving the semantic list, ordinary Tab navigation, and native button
activation. Focus movement does not activate a card.

Command list semantics use Tessellate Command, and the palette uses the shared
shortcut/focus hook. Drive Catalog owns the platform shortcut choice, search
scoring, result actions, styling, and localized labels. The inspector uses a
Tessellate resize handle; its dock, layout and visibility are app state.

## Read this first: testable contract

| State | Event | Result |
| --- | --- | --- |
| Palette closed | Platform command shortcut or launcher activation | Modal opens and focuses its input |
| Palette open | Typing, arrows, Enter | Filter, move selection, or run one caller-supplied action after closing |
| Palette open | Escape or Close | Dismiss without an action; restore focus to the previous control |
| Modal / menu open | Escape | Restore the owning trigger; never write feature state |
| Tabs or cover grid focused | Arrow key | Move through the control using the appropriate keyboard behavior |

Invariants: no app bridge or feature dependencies in this folder; visible
keyboard focus; controls have accessible names; palette registration is
injected and cannot do work on its own. The contrast test covers semantic
foreground and focus tokens. Playwright checks initial focus, Escape, choice
activation, tabs, menus, and the reusable controls. These are targeted checks,
not a full accessibility audit or evidence of a native desktop launch.

## Original placeholder artwork

`artwork/` contains output from the Tkinter app's original geometric poster
renderer. Rebuild them with `python3 scripts/generate-classic-artwork.py`
from the Tauri prototype directory (requires Pillow). Tauri ships the pixels
locally and picks a stable variant; it does not run Python or fetch artwork at
runtime. Covers are decorative and the grid captions identify the item.

## Resource rail

The shared rail adapts the [Panelo Resource Sidebar Row and Glyph](https://github.com/raycanvas-ai/paneloui/blob/e619cf03231e4724dc8212070c1ad5dcd76cd4be/components/panelo/blocks/sidebars/one/sidebar.tsx#L481-L503)
under the [Panelo MIT license](../../licenses/panelo-ui.txt). The compact row,
aligned glyph and quiet selection reuse shared shadcn buttons and local tokens.
No registry theme, runtime package, sample navigation, agent kit, or paid code
is included. The feature owns labels, active state and filter actions, while
each rail group keeps independent keyboard-operable pressed states. Compare
the real catalog at wide and narrow widths before calling the look finished;
the Tk default stays the exact native parity reference.

## Appearance

The toolbar offers System (default), Light, and Dark. The choice is stored
locally and applied before React renders, with System resolved from the
WebView's color-scheme preference. A manual choice ignores OS changes;
selecting System again immediately takes on the current preference. The
Tauri title bar itself is OS-managed. Layout, artwork, selection and keyboard
focus stay unchanged. Browser checks cover both palettes, selection
preservation, manual overrides across reload, and returning to System.
