# Apple movie lookup

For a movie, **Look up online → Apple Movies** is the default provider and does
not require an account or key. Choose the storefront (for example **BR** or
**US**), search, and select and preview the exact result. Apple's title search
may return no movies even when they are listed. Paste a legacy iTunes movie URL
ending in `/id123456789`, or enter the numeric ID by itself, for exact lookup.
A link's store country takes precedence over the form's country. Modern Apple TV
links with `umc.cmc…` identifiers do not have a numeric iTunes ID and cannot be
used as exact references. Available titles differ by storefront. TMDB remains an explicit alternative, and TVmaze still handles TV.

The [iTunes Search API](https://performance-partners.apple.com/search-api) receives
only the entered title and storefront, then the selected Apple ID for preview.
The optional year prefers exact storefront release dates. If none match, the
app shows the other candidates with a warning and does not select one for you.
Drive Catalog
can save the title, release date, genre, and source link to its own catalog
only after confirmation. It does not download Apple posters or promotional
media, or replace existing artwork or original files.

## Optional MCP lookup by ID

By default the local MCP server remains offline. If you launch it with
`--enable-itunes-lookup`, the client can explicitly call `lookup_itunes_movie`
with a public numeric iTunes ID and a storefront country. The tool sends only
those two values to Apple. It does not query, send from, or modify the local
catalog and does not require a token. A client with web search can find an
iTunes link from just a movie title and year, then verify its numeric ID with
this tool. Use Drive Catalog's preview to save verified tags to a local file.
