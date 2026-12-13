"""Exercise a source or frozen MCP launcher through actual subprocess pipes."""
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from app.infrastructure.database import initialize, open_db


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_mcp_launcher(command, *, timeout=30):
    with TemporaryDirectory(prefix="dc-mcp-") as temporary:
        fixture = Path(temporary)
        catalog = fixture / "test catalog #1.sqlite3"
        initialize(catalog)
        with closing(open_db(catalog)) as db, db:
            db.execute("INSERT INTO drives VALUES (?,?,?)", ("Fixture", "/private-mount-marker", "test"))
            db.execute("INSERT INTO files VALUES (?,?,?,?,?,?)",
                       ("Fixture", "Movies/Probe.mkv", 42, "fixture", 0, ""))
            db.execute("INSERT INTO file_details VALUES (?,?,?,?)",
                       ("Fixture", "Movies/Probe.mkv",
                        json.dumps({"Title": "Probe film", "Notes": "private-note-marker"}), b"artwork-marker"))

        hello = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                            "clientInfo": {"name": "bundle-smoke", "version": "1"}}}
        ready = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        tools = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        search = {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                  "params": {"name": "search_files", "arguments": {"query": "Probe"}}}
        payload = b"".join(json.dumps(frame).encode() + b"\n" for frame in (hello, ready, tools, search))
        expected = [{"drive": "Fixture", "relative_path": "Movies/Probe.mkv",
                     "category": "Movies & videos", "size_bytes": 42}]
        env = dict(os.environ)
        for key in ("DISPLAY", "WAYLAND_DISPLAY", "TMDB_READ_TOKEN"):
            env.pop(key, None)

        def launch(path, *, opt_in=False, input_bytes=payload):
            flags = ["--enable-itunes-lookup"] if opt_in else []
            return subprocess.run([*command, "--catalog", str(path), *flags],
                                  input=input_bytes, capture_output=True,
                                  cwd=fixture, env=env, timeout=timeout)

        unchanged = catalog.read_bytes()
        offline = ["list_drives", "search_files"]
        for opt_in in (False, True):
            reply = launch(catalog, opt_in=opt_in)
            require(reply.returncode == 0 and reply.stderr == b"", "MCP process failed or wrote diagnostics")
            rows = list(map(json.loads, reply.stdout.splitlines()))
            require([row["id"] for row in rows] == [1, 2, 3], "Unexpected MCP stdout framing")
            require(rows[0]["result"]["protocolVersion"] == "2025-11-25", "Unexpected MCP protocol")
            advertised = [tool["name"] for tool in rows[1]["result"]["tools"]]
            require(advertised == offline + (["lookup_itunes_movie"] if opt_in else []),
                    "Only the expected read-only tools may be advertised")
            result = rows[2]["result"]["structuredContent"]
            require(result["files"] == expected, "MCP did not return the expected bounded fixture record")
            require(not any(marker in reply.stdout for marker in
                            (b"private-mount-marker", b"private-note-marker", b"artwork-marker")),
                    "MCP returned private fixture fields")

        missing = fixture / "missing.sqlite3"
        failure = launch(missing, input_bytes=b"")
        require(failure.returncode != 0 and not failure.stdout and not missing.exists(),
                "The launcher must not create a missing catalog")
        require(str(missing).encode() not in failure.stderr, "MCP diagnostics exposed the database path")
        require(catalog.read_bytes() == unchanged, "MCP unexpectedly modified the catalog")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python -m tests.mcp_bundle_smoke /path/to/binary [--mcp]")
    check_mcp_launcher(sys.argv[1:])
