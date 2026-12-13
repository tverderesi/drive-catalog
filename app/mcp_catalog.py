"""Drive Catalog read-only, opt-in newline-delimited MCP on stdio."""

import argparse
import json
from pathlib import Path
import sys

from app.infrastructure.mcp_catalog import CatalogReadError, MAX_RESULTS, list_drives, readonly_catalog, search_files

PROTOCOL = "2025-11-25"
MAX_LINE = 32768
LIMIT = {"type": "integer", "minimum": 1, "maximum": MAX_RESULTS, "default": 20}
ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
TOOLS = [
    {
        "name": "list_drives",
        "description": "List saved drive labels. Results do not report mount paths or online status.",
        "inputSchema": {"type": "object", "properties": {"limit": LIMIT}, "additionalProperties": False},
        "annotations": ANNOTATIONS,
    },
    {
        "name": "search_files",
        "description": "Find saved file locations by filename, relative path, title or show. No file contents are read.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 2, "maxLength": 200},
                "drive": {"type": "string", "minLength": 1, "maxLength": 128},
                "limit": LIMIT,
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "annotations": ANNOTATIONS,
    },
]

class RequestError(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


def checked_string(value, low, high):
    if not isinstance(value, str):
        raise RequestError(-32602, "Expected a text search argument.")
    value = value.strip()
    if not low <= len(value) <= high or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise RequestError(-32602, "Search argument is empty, too long, or contains control characters.")
    return value


def pack(payload, error=False):
    return {
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=True)}],
        "structuredContent": payload,
        "isError": error,
    }


class Server:
    def __init__(self, catalog):
        self.catalog = catalog
        self.phase = "new"

    def dispatch(self, method, params):
        if method == "initialize":
            info = params.get("clientInfo")
            if (self.phase != "new" or not isinstance(params.get("protocolVersion"), str)
                    or not isinstance(params.get("capabilities"), dict) or not isinstance(info, dict)
                    or not isinstance(info.get("name"), str) or not isinstance(info.get("version"), str)):
                raise RequestError(-32602, "Invalid or repeated initialize request.")
            self.phase = "initialized"
            return {"protocolVersion": PROTOCOL, "serverInfo": {"name": "drive-catalog", "version": "0.1.0"},
                    "capabilities": {"tools": {"listChanged": False}}}
        if method == "ping":
            return {}
        if self.phase != "ready":
            raise RequestError(-32002, "Initialize the MCP session first.")
        if method == "tools/list":
            if params.get("cursor") is not None:
                raise RequestError(-32602, "Invalid tools cursor.")
            return {"tools": TOOLS}
        if method != "tools/call":
            raise RequestError(-32601, "Method not found.")
        name = params.get("name")
        if name not in ("list_drives", "search_files"):
            raise RequestError(-32602, "Unknown tool.")
        args = params.get("arguments", {})
        allowed = {"limit"} if name == "list_drives" else {"limit", "query", "drive"}
        if not isinstance(args, dict) or not args.keys() <= allowed:
            raise RequestError(-32602, "Unknown or invalid tool arguments.")
        limit = args.get("limit", 20)
        if type(limit) is not int or not 1 <= limit <= MAX_RESULTS:
            raise RequestError(-32602, "Limit must be an integer between 1 and 50.")
        try:
            if name == "list_drives":
                return pack(list_drives(self.catalog, limit))
            drive = checked_string(args["drive"], 1, 128) if "drive" in args else None
            return pack(search_files(self.catalog, checked_string(args.get("query"), 2, 200), drive, limit))
        except CatalogReadError as error:
            return pack({"error": str(error)}, error=True)

    def handle(self, message):
        if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0"
                or not isinstance(message.get("method"), str)):
            return failure(None, -32600, "Invalid request.")
        method = message["method"]
        if "id" not in message:
            if method == "notifications/initialized" and self.phase == "initialized":
                self.phase = "ready"
            return None
        req_id = message["id"]
        if type(req_id) not in (int, str):
            return failure(None, -32600, "Invalid request ID.")
        params = message.get("params", {})
        if not isinstance(params, dict):
            return failure(req_id, -32602, "Expected object parameters.")
        try:
            return {"jsonrpc": "2.0", "id": req_id, "result": self.dispatch(method, params)}
        except RequestError as error:
            return failure(req_id, error.code, error.message)


def failure(req_id, code, error):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": error}}


def reject_non_json_constant(_):
    raise ValueError("Not a JSON constant.")


def serve(catalog, source, output):
    server = Server(catalog)
    while True:
        line = source.readline(MAX_LINE + 1)
        if not line:
            return
        if len(line) > MAX_LINE:
            while line and not line.endswith(b"\n"):
                line = source.readline(MAX_LINE + 1)
            reply = failure(None, -32700, "Message exceeds the stdio receive limit.")
        else:
            try:
                reply = server.handle(json.loads(line.decode("utf-8"), parse_constant=reject_non_json_constant))
            except (ValueError, RecursionError):
                reply = failure(None, -32700, "Invalid JSON.")
        if reply is not None:
            output.write(json.dumps(reply, ensure_ascii=True).encode("utf-8") + b"\n")
            output.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", required=True, type=Path, help="Path to the existing Drive Catalog SQLite database.")
    args = parser.parse_args(argv)
    if sys.stdin is None or sys.stdout is None:
        # A Windows GUI-subsystem executable may have no Python stdio even
        # when the caller requested pipes. Use the separate console build.
        if sys.stderr is not None:
            print("Drive Catalog MCP needs stdin and stdout. On Windows use the MCP companion executable.",
                  file=sys.stderr)
        return 1
    try:
        with readonly_catalog(args.catalog):
            pass
    except CatalogReadError as error:
        print(str(error), file=sys.stderr)
        return 1
    serve(args.catalog, sys.stdin.buffer, sys.stdout.buffer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
