# Local, read-only catalog MCP

Run the catalog MCP server as a subprocess from a source checkout. Configure a
trusted MCP host to launch the checkout's Python interpreter with:

```text
python -m app.mcp_catalog --catalog /path/to/existing/catalog.sqlite3
```

On Windows use an absolute path with the correct escaping for the host's
configuration format. Set its subprocess working directory to the checkout.
There is no listener, HTTP endpoint, account connection, or startup scan.
Do not paste real paths into a support request or share them publicly.

## Gemini CLI

Add this entry to the local [Gemini CLI MCP settings][gemini-mcp]. Replace the
example paths on your own machine and leave tool confirmation enabled:

```json
{
  "mcpServers": {
    "drive-catalog": {
      "command": "/absolute/path/to/python3",
      "cwd": "/absolute/path/to/drive-catalog",
      "args": ["-m", "app.mcp_catalog", "--catalog", "/absolute/path/to/catalog.sqlite3"],
      "trust": false
    }
  }
}
```

Your [Gemini authentication][gemini-auth] is configured separately. Do not place
the Gemini API key in this server entry; catalog tools use no API key and
make no network requests. A separate [iTunes ID tool](apple-movies.md#optional-mcp-lookup-by-id)
is available only if you explicitly enable it. The Gemini client may send selected tool
results to Google as chat context when you invoke a tool. The tools return
catalog metadata only by default, never media contents.

The connector implements the [MCP 2025-11-25 lifecycle][lifecycle],
[stdio transport][stdio], and [tools][tools]. It exposes:

- `list_drives`: saved drive labels, up to 50 per request, never mount paths or
  live online status.
- `search_files`: case-insensitive substring search across saved relative paths
  and saved Title/Show. The result contains only drive label, validated relative
  path, category, and byte size where known. Optionally filter by an exact drive
  label. Use at least two characters and add a narrower term if truncated.

File names and labels themselves may be private. Enable the connector only for a
host you trust with that information. Neither command opens media files or
returns raw metadata, artwork, database location, mounted roots, or credentials.
There is no write, edit, rename, delete, scan, or migration tool.

The database connection uses SQLite URI `mode=ro` and `PRAGMA query_only=ON`,
without a temp-file-backed query workspace. It never creates a missing database,
modifies catalog records, or runs a schema migration. SQLite can create or use
its normal WAL shared-reader bookkeeping sidecars if required by the database
mode; the connector does not manage them. Requests and query workloads are
bounded, and failures return a generic path-free message. The existing desktop
app can still operate normally.

Run the stdio, privacy and read-only fixture tests with
`python -m unittest tests.test_mcp_catalog -v`.

[lifecycle]: https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle
[stdio]: https://modelcontextprotocol.io/specification/2025-11-25/basic/transports
[tools]: https://modelcontextprotocol.io/specification/2025-11-25/server/tools

[gemini-mcp]: https://geminicli.com/docs/tools/mcp-server/
[gemini-auth]: https://geminicli.com/docs/get-started/authentication/
