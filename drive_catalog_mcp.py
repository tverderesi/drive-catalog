"""Console-only entry point for the packaged Drive Catalog MCP server."""
from app.mcp_catalog import main


if __name__ == "__main__":
    raise SystemExit(main())
