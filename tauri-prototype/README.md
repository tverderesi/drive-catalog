# Drive Catalog Tauri prototype

This folder is a first, isolated desktop slice. It does not replace the Tkinter
app, share its identifier, open its SQLite database, migrate data, or ship a
release. No Electron or web components are used.

Run with Node 24, pnpm 10.33.2 and the [Tauri v2 prerequisites](https://v2.tauri.app/start/prerequisites/):

    pnpm install --frozen-lockfile
    pnpm tauri dev

The first screen is an iTunes-style cover grid with eight fictional entries,
search, media filters, sorting, poster placeholders, and a read-only inspector.
English, PT-BR and Spanish use the same translation keys. This is not yet a
performance measurement or a visual parity claim.

## Feature map and invariants

Entry point: CatalogRoute → CatalogPage → CatalogProvider → CatalogLibrary.
The [frontend architecture](https://github.com/tverderesi/arch_docs/blob/main/frontend-architecture.md)
keeps the Zod entity, stateless catalog service, TanStack Query hook, context,
component, page and route separate. The [backend architecture](https://github.com/tverderesi/arch_docs/blob/main/backend-architecture.md)
keeps the command delivery separate from the embedded fixture reader. Add a
storage port only when a second adapter is needed.

| State or event | Owner | Observable outcome |
| --- | --- | --- |
| Open catalog | Query hook | Loading becomes validated ready data, or error |
| Retry after failure | Query hook | A single read is retried; no writes |
| Search, sort, filter | Hook and entity | Same inventory, different projection |
| Inspect a result | Hook | File Info shows that visible entry; filtering it out hides the inspector |

The desktop bridge exposes exactly one fixture-only command. It accepts no
paths or parameters, uses no filesystem APIs, plugins or network access, and
returns only the fixed fixture. The browser dev route uses the same fixture to
test UI behavior; a production browser without Tauri shows a load error rather
than pretending it is the desktop app. No mutation is available.

## Verification and next slice

    pnpm lint
    pnpm typecheck
    pnpm test
    pnpm build
    pnpm exec playwright install chromium
    pnpm test:e2e

The browser test is not native runtime evidence. On a supported Mac or Windows
machine, launch the compiled prototype and separately verify the Rust command,
window/menu behavior and large-catalog scrolling before drawing conclusions.
Next: wire explicit folder selection and the fresh Tauri-owned inventory
into the desktop UI, then measure grid behavior on the same large fixture.
Tk catalogs are not imported. The window still shows fixtures; the developer
CLI can rehearse a separate database with disposable media folders only:

    python3 scripts/check-fresh-catalog.py src-tauri/target/debug/drive-catalog-prototype

The check starts a separate process for each scan and search. It takes both
fictional folders offline before searching, including a search by the drive
that holds only a TV episode. It checks stable source IDs, read-only browsing,
bounded pages, and unchanged media. No rescan, metadata editing, or release.

## UI primitives

The feature components use the vendored [shadcn/ui](https://ui.shadcn.com/)
New York v4 Button, Badge, Card, Input, Label, and Native Select under
`src/design_system/ui`. Their MIT notice is included in `licenses/shadcn-ui.txt`.
Tailwind tokens map them to the prototype's palette. The cover grid and posters
remain app-specific; shared primitives depend on neither feature state nor Tauri.
Selectors use real HTML select elements for native keyboard behavior.
See [the design-system guide](src/design_system/README.md). In the dev server,
open `/design-system` for a component and state gallery; production excludes it.

## Readme map

- [Catalog behavior and verification](src/features/catalog/README.md)
- [Design system, ownership and keyboard contract](src/design_system/README.md)

## Tk SQLite compatibility check

The next slice runs a Rust read-only adapter against a fresh SQLite catalog
created by the existing Tk initializer and metadata repository, not a
handwritten copy of their schema. It is test-only: the prototype window still
reads its embedded fixtures and cannot open a user catalog.

From `tauri-prototype/`, choose a nonexistent path in a disposable directory:

    python3 scripts/create-sqlite-compat-fixture.py /tmp/dc-fixture/catalog.sqlite3
    DRIVE_CATALOG_SQLITE_FIXTURE=/tmp/dc-fixture/catalog.sqlite3 cargo test --manifest-path src-tauri/Cargo.toml

The CSV-like projection stays inside the tests. It returns drive label, size,
and saved title only. Tests check deterministic bounded pages, invalid bounds,
mount-root and path exclusion by type, missing database refusal, and unchanged
bytes. CI requires the generated fixture. Artwork, classification, file access,
and wiring a real catalog into the window remain separate.
