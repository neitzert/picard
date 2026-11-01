# PICARD

Protocol-Introspecting Chunk Adapter for Resilient Data.

## MCP Server

PICARD exposes scattered encrypted storage as MCP tools. To connect:

```json
{
  "mcpServers": {
    "picard-store": {
      "command": "picard-mcp",
      "env": {
        "PICARD_PASSPHRASE": "your-passphrase-here"
      }
    }
  }
}
```

Or with Python directly:

```json
{
  "mcpServers": {
    "picard-store": {
      "command": "python",
      "args": ["-m", "picard.mcp_server"],
      "env": {
        "PICARD_PASSPHRASE": "your-passphrase-here"
      }
    }
  }
}
```

## Skills

- `picard-store` — scattered encrypted storage for agents (see `.claude/skills/picard-store.md`)
- `update-adapter` — verify and fix adapter API endpoints, add `_API_DOCS_URL`/`_API_VERSION`/`_LAST_VERIFIED`/`_AUTH_TYPE` metadata (see `.claude/skills/update-adapter.md`)
- `adapter-from-spec` — generate a new adapter from an OpenAPI spec, REST docs page, or RFC URL (see `.claude/skills/adapter-from-spec.md`)

## Running Tests

```bash
pip install -e ".[dev]"
python -m pytest --tb=short -q -p no:timeout
```

## Key Files

- `picard/orchestrator.py` — core API (put/get/ls/rm/mkdir/tree)
- `picard/mcp_server.py` — MCP tool server
- `picard/cli.py` — CLI (34 commands)
- `picard/web.py` — web dashboard (dark/light, drag-and-drop, health, Tor/VPN routing, browser mode)
- `picard/webdav_server.py` — WebDAV server for native OS file manager access
- `picard/adapters/` — 260 protocol adapters
- `picard/tor.py` — Tor manager (hidden services, SOCKS5 proxy)
- `picard/tor_proxy.py` — per-adapter Tor SOCKS5 routing
- `picard/config.py` — config with tor_proxy, browser_mode per adapter
