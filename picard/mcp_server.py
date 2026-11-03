"""PICARD MCP server — expose scattered storage as agent tools.

Run with: picard-mcp
Or: python -m picard.mcp_server

The passphrase comes from PICARD_PASSPHRASE or the system keyring (`picard keyring set`).
Without one, reads and writes fail with a message that says so.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import posixpath
import sys
from pathlib import Path

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import TextContent, Tool
except ImportError:
    print(
        "error: 'mcp' package not found.\n"
        "Install it with:  pip install 'picard[mcp]'",
        file=sys.stderr,
    )
    sys.exit(1)

from picard.adapters.filesystem import FilesystemAdapter
from picard.index import Index
from picard.journal import Journal
from picard.orchestrator import Orchestrator

_orch: Orchestrator | None = None
_index: Index | None = None


def _passphrase() -> str:
    """Looked up on every call, so `picard keyring set` takes effect without a restart."""
    from picard.passphrase import get_passphrase

    pp = get_passphrase(_index.path if _index is not None else None)
    if not pp:
        raise RuntimeError(
            "no passphrase available. Set PICARD_PASSPHRASE in the environment, "
            "or store it with `picard keyring set`."
        )
    return pp


def _get_orchestrator() -> tuple[Orchestrator, Index]:
    global _orch, _index
    if _orch is not None and _index is not None:
        return _orch, _index
    from picard.runtime import build_runtime

    rt = build_runtime()
    _orch, _index = rt.orchestrator, rt.index
    return _orch, _index


TOOLS = [
    Tool(
        name="picard_put",
        description=(
            "Store content at a virtual path in PICARD's scattered encrypted storage. "
            "Data is encrypted with AES-256-GCM, chunked, and scattered across protocol adapters. "
            "Expect ~100ms per 64KB block for key derivation. Your data might survive. It might not."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Virtual path (e.g., '/agent/notes/today.md')",
                },
                "content": {
                    "type": "string",
                    "description": "Content to store",
                },
                "encoding": {
                    "type": "string",
                    "enum": ["utf-8", "base64"],
                    "default": "utf-8",
                    "description": "Content encoding. Use base64 for binary data.",
                },
            },
            "required": ["path", "content"],
        },
    ),
    Tool(
        name="picard_get",
        description=(
            "Retrieve content from a virtual path. Returns the stored content, "
            "decrypted and reassembled from scattered chunks. "
            "Returns an error if the path doesn't exist or chunks are missing."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Virtual path to retrieve",
                },
                "encoding": {
                    "type": "string",
                    "enum": ["utf-8", "base64"],
                    "default": "utf-8",
                    "description": "Output encoding. Use base64 for binary data.",
                },
                "version": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Read this older version instead of the newest (see picard_versions).",
                },
            },
            "required": ["path"],
        },
    ),
    Tool(
        name="picard_ls",
        description=(
            "List contents of a virtual directory. Returns entries with path, type, and size."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "default": "/",
                    "description": "Directory path to list",
                },
            },
        },
    ),
    Tool(
        name="picard_rm",
        description=(
            "Delete a file. By default (the server's rm_mode setting, normally 'purge') this is "
            "permanent: every version is removed and so are its chunks on every adapter. With "
            "mode='tombstone' the file is only hidden and its history is kept, so picard_undelete "
            "can bring it back until picard_purge or picard_prune frees the space."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Virtual path to delete",
                },
                "mode": {
                    "type": "string",
                    "enum": ["purge", "tombstone"],
                    "description": "purge = delete everything; tombstone = hide it but keep history. Default: the server's setting.",
                },
            },
            "required": ["path"],
        },
    ),
    Tool(
        name="picard_mkdir",
        description="Create a virtual directory. Creates parent directories automatically.",
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Directory path to create",
                },
            },
            "required": ["path"],
        },
    ),
    Tool(
        name="picard_stat",
        description=(
            "Get metadata about a stored path: size, type (regular/directory/symlink), "
            "version, timestamps, mode."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Virtual path to inspect",
                },
            },
            "required": ["path"],
        },
    ),
    Tool(
        name="picard_tree",
        description="Get a directory tree as a nested structure.",
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "default": "/",
                    "description": "Root path for the tree",
                },
            },
        },
    ),
    Tool(
        name="picard_verify",
        description=(
            "Check if a file's chunks are still intact on their adapters. "
            "Returns chunk-level integrity status. Use this before trusting a read."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Virtual path to verify",
                },
            },
            "required": ["path"],
        },
    ),
    Tool(
        name="picard_cp",
        description=(
            "Copy a file to a new path. No data is re-uploaded: the copy shares the original's chunks."
        ),
        inputSchema={
            "type": "object",
            "properties": {'src': {'type': 'string', 'description': 'Existing virtual path'}, 'dst': {'type': 'string', 'description': 'New virtual path'}},
            "required": ['src', 'dst'],
        },
    ),
    Tool(
        name="picard_mv",
        description=(
            'Rename a path, moving its whole version history. An existing destination is replaced.'
        ),
        inputSchema={
            "type": "object",
            "properties": {'src': {'type': 'string', 'description': 'Existing virtual path'}, 'dst': {'type': 'string', 'description': 'New virtual path'}},
            "required": ['src', 'dst'],
        },
    ),
    Tool(
        name="picard_find",
        description=(
            'Find stored paths that start with a prefix.'
        ),
        inputSchema={
            "type": "object",
            "properties": {'prefix': {'type': 'string', 'description': 'Path prefix, matched literally'}},
            "required": ['prefix'],
        },
    ),
    Tool(
        name="picard_du",
        description=(
            'Storage usage per adapter, plus the space held by old versions and deleted files that picard_purge / picard_prune would free, and any chunk deletions still pending.'
        ),
        inputSchema={
            "type": "object",
            "properties": {},
        },
    ),
    Tool(
        name="picard_versions",
        description=(
            "List the versions of a path (version number, time, size, type; a deleted file shows a 'tombstone')."
        ),
        inputSchema={
            "type": "object",
            "properties": {'path': {'type': 'string', 'description': 'Virtual path'}},
            "required": ['path'],
        },
    ),
    Tool(
        name="picard_rollback",
        description=(
            'Make an older version of a path the newest again (creates a new version; nothing is lost).'
        ),
        inputSchema={
            "type": "object",
            "properties": {'path': {'type': 'string', 'description': 'Virtual path'}, 'version': {'type': 'integer', 'minimum': 1}},
            "required": ['path', 'version'],
        },
    ),
    Tool(
        name="picard_trash",
        description=(
            "List files hidden by picard_rm mode='tombstone' that picard_undelete can still restore."
        ),
        inputSchema={
            "type": "object",
            "properties": {},
        },
    ),
    Tool(
        name="picard_undelete",
        description=(
            "Bring back a file hidden by picard_rm mode='tombstone'."
        ),
        inputSchema={
            "type": "object",
            "properties": {'path': {'type': 'string', 'description': 'Virtual path'}},
            "required": ['path'],
        },
    ),
    Tool(
        name="picard_purge",
        description=(
            'PERMANENTLY delete a path with every version and free its space. Works on hidden (deleted) files too. Cannot be undone.'
        ),
        inputSchema={
            "type": "object",
            "properties": {'path': {'type': 'string', 'description': 'Virtual path'}},
            "required": ['path'],
        },
    ),
    Tool(
        name="picard_prune",
        description=(
            'PERMANENTLY drop all but the newest N versions of a path and free their space.'
        ),
        inputSchema={
            "type": "object",
            "properties": {'path': {'type': 'string', 'description': 'Virtual path'}, 'keep': {'type': 'integer', 'minimum': 1, 'description': 'How many of the newest versions to keep'}},
            "required": ['path', 'keep'],
        },
    ),
    Tool(
        name="picard_rotate_key",
        description=(
            'Seal new chunks for an adapter under a fresh key. Existing chunks stay readable; use picard_reseal to re-seal them.'
        ),
        inputSchema={
            "type": "object",
            "properties": {'adapter': {'type': 'string', 'description': 'Adapter name (see picard_du)'}},
            "required": ['adapter'],
        },
    ),
    Tool(
        name="picard_reseal",
        description=(
            'Re-seal stored chunks under the current key after picard_rotate_key. Slow on a large store; dry_run only counts.'
        ),
        inputSchema={
            "type": "object",
            "properties": {'adapter': {'type': 'string', 'description': 'Only chunks on this adapter'}, 'path': {'type': 'string', 'description': 'Only this path (every version)'}, 'dry_run': {'type': 'boolean', 'default': False}},
        },
    ),
    Tool(
        name="picard_recover",
        description=(
            'Clean up after interrupted writes: deletes chunks they left behind and retries chunk deletions that failed. Safe while other writes run (it skips operations that are still active).'
        ),
        inputSchema={
            "type": "object",
            "properties": {'force': {'type': 'boolean', 'default': False, 'description': 'Also clean operations that look idle but are not old yet'}},
        },
    ),
    Tool(
        name="picard_gc",
        description=(
            'Find chunks on the backends that no file references (left by a hard kill, a lost journal) and delete them. '
            'Reports only unless dry_run is false. Only touches chunks older than min_age seconds, so writes in flight are safe.'
        ),
        inputSchema={
            "type": "object",
            "properties": {
                'dry_run': {'type': 'boolean', 'default': True, 'description': 'Report what would be deleted without deleting'},
                'min_age': {'type': 'number', 'default': 3600, 'description': 'Ignore chunks written less than this many seconds ago'},
                'adapter': {'type': 'string', 'description': 'Only this adapter'},
            },
        },
    ),
    Tool(
        name="picard_keyring_status",
        description=(
            "Where this server finds the store's passphrase (environment, system keyring or nowhere) and whether the store is sealed. Never returns the passphrase."
        ),
        inputSchema={
            "type": "object",
            "properties": {},
        },
    ),
    Tool(
        name="picard_wizard",
        description=(
            "Generate a new PICARD storage adapter from an API spec URL or docs page. "
            "Accepts OpenAPI/Swagger JSON or YAML (no LLM needed), REST docs pages, or RFC URLs "
            "(requires PICARD_LLM_KEY or a local endpoint via PICARD_LLM_URL). "
            "Returns the generated Python source code and, unless dry_run=true, writes it to "
            "picard/adapters/. Always review the output before committing."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "API spec URL (OpenAPI JSON/YAML), REST docs page, or RFC URL",
                },
                "dry_run": {
                    "type": "boolean",
                    "default": False,
                    "description": "If true, validate and return code without writing the file",
                },
                "filename": {
                    "type": "string",
                    "description": "Output filename override (default: derived from _NAME constant)",
                },
            },
            "required": ["url"],
        },
    ),
    Tool(
        name="picard_check_docs",
        description=(
            "Check if an adapter's API docs have changed since it was last verified. "
            "Fetches the _API_DOCS_URL, strips HTML noise, computes a content hash, and "
            "compares to the stored _API_DOCS_HASH. "
            "Returns status per adapter: 'changed', 'unchanged', 'new' (no stored hash yet), "
            "'fetch_error' (URL unreachable), or 'no_url'. "
            "Use this to know when an adapter needs re-verification with the update-adapter skill."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "adapter_name": {
                    "type": "string",
                    "description": "Adapter name or filename (e.g. 'github_commit' or 'github_commit_note_adapter.py'). Omit with check_all=true to check everything.",
                },
                "check_all": {
                    "type": "boolean",
                    "default": False,
                    "description": "Check all adapters (runs concurrently, may take a minute).",
                },
            },
        },
    ),
    Tool(
        name="picard_adapter_docs_status",
        description=(
            "Return a summary of how many adapters are missing API docs metadata "
            "(_API_DOCS_URL, _API_VERSION, _LAST_VERIFIED, _AUTH_TYPE). "
            "Groups by provider family and returns the top families by count, "
            "so you can prioritize verification waves with the update-adapter skill."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "top_n": {
                    "type": "integer",
                    "default": 20,
                    "description": "Number of top families to return",
                },
            },
        },
    ),
]

server = Server("picard-store")

# Tools that change data, keys or files. PICARD_MCP_READONLY=1 hides them and refuses to run them,
# for an agent that should be able to look but not touch.
MUTATING_TOOLS = frozenset({
    "picard_put", "picard_rm", "picard_mkdir", "picard_cp", "picard_mv", "picard_rollback",
    "picard_undelete", "picard_purge", "picard_prune", "picard_rotate_key", "picard_reseal",
    "picard_recover", "picard_gc", "picard_wizard",
})


def _readonly() -> bool:
    return os.environ.get("PICARD_MCP_READONLY", "").strip().lower() in ("1", "true", "yes", "on")


@server.list_tools()
async def list_tools():
    if _readonly():
        return [t for t in TOOLS if t.name not in MUTATING_TOOLS]
    return TOOLS


def _sanitize_path(path: str) -> str:
    """Normalize a virtual path: collapse ``..``, strip nulls."""
    path = path.replace("\x00", "")
    path = posixpath.normpath(path)
    if path == ".":
        path = "/"
    return path


def _validate_path(path: str) -> str | None:
    """Return an error message if *path* is invalid, else None."""
    if not path:
        return "path must not be empty"
    if "\x00" in path:
        return "path must not contain null bytes"
    if len(path) > 4096:
        return "path must not exceed 4096 characters"
    return None


@server.call_tool()
async def call_tool(name: str, arguments: dict):
    if name in MUTATING_TOOLS and _readonly():
        return [TextContent(type="text", text=f"error: {name} is disabled (PICARD_MCP_READONLY is set)")]
    try:
        orch, index = _get_orchestrator()
    except Exception as e:
        return [TextContent(type="text", text=f"error: {e}")]

    try:
        _PATH_TOOLS = {
            "picard_put", "picard_get", "picard_rm",
            "picard_mkdir", "picard_stat", "picard_verify",
            "picard_ls", "picard_tree",
            "picard_versions", "picard_rollback", "picard_undelete", "picard_purge", "picard_prune",
        }
        _PATH_REQUIRED = {
            "picard_put", "picard_get", "picard_rm",
            "picard_mkdir", "picard_stat", "picard_verify",
            "picard_versions", "picard_rollback", "picard_undelete", "picard_purge", "picard_prune",
        }
        for key in {"picard_cp": ("src", "dst"), "picard_mv": ("src", "dst")}.get(name, ()):
            err = _validate_path(arguments.get(key, ""))
            if err:
                return [TextContent(type="text", text=f"error: {key}: {err}")]
            arguments[key] = _sanitize_path(arguments[key])
        if name in _PATH_REQUIRED:
            err = _validate_path(arguments.get("path", ""))
            if err:
                return [TextContent(type="text", text=f"error: {err}")]
        if name in _PATH_TOOLS and "path" in arguments:
            arguments["path"] = _sanitize_path(arguments["path"])

        if name == "picard_put":
            path = arguments["path"]
            content = arguments["content"]
            encoding = arguments.get("encoding", "utf-8")

            if encoding == "base64":
                data = base64.b64decode(content)
            else:
                data = content.encode("utf-8")

            pp = _passphrase()
            parent = "/".join(path.split("/")[:-1]) or "/"
            if parent != "/":
                try:
                    await orch.mkdir(parent, parents=True)
                except Exception:
                    pass

            manifest = await orch.put(path, data, pp)
            return [TextContent(
                type="text",
                text=json.dumps({
                    "status": "stored",
                    "path": manifest.path,
                    "size": manifest.original_size,
                    "blocks": manifest.total_blocks,
                    "version": manifest.version,
                    "manifest_id": manifest.manifest_id,
                }),
            )]

        elif name == "picard_get":
            path = arguments["path"]
            encoding = arguments.get("encoding", "utf-8")
            pp = _passphrase()
            if arguments.get("version") is not None:
                data = await orch.get_version(path, int(arguments["version"]), pp)
            else:
                data = await orch.get(path, pp)

            if encoding == "base64":
                content = base64.b64encode(data).decode("ascii")
            else:
                content = data.decode("utf-8", errors="replace")

            return [TextContent(type="text", text=content)]

        elif name == "picard_ls":
            path = arguments.get("path", "/")
            children = index.list_children_with_metadata(path)
            entries = [
                {
                    "path": c["path"],
                    "name": c["name"],
                    "type": c["type"],
                    "size": c["size"],
                    "version": c["version"],
                }
                for c in children
            ]
            return [TextContent(type="text", text=json.dumps(entries, indent=2))]

        elif name == "picard_rm":
            path = arguments["path"]
            mode = arguments.get("mode")
            if mode not in (None, "purge", "tombstone"):
                return [TextContent(type="text", text="error: mode must be 'purge' or 'tombstone'")]
            ok = await orch.rm(path, mode=mode)
            used = mode or orch.rm_mode
            out = {"status": "deleted" if ok else "not_found", "path": path}
            if ok:
                out["mode"] = used
                out["restorable"] = used == "tombstone"
            return [TextContent(type="text", text=json.dumps(out))]

        elif name == "picard_cp":
            await orch.cp(arguments["src"], arguments["dst"])
            return [TextContent(type="text", text=json.dumps(
                {"status": "copied", "src": arguments["src"], "dst": arguments["dst"]}))]

        elif name == "picard_mv":
            await orch.mv(arguments["src"], arguments["dst"])
            return [TextContent(type="text", text=json.dumps(
                {"status": "moved", "src": arguments["src"], "dst": arguments["dst"]}))]

        elif name == "picard_find":
            return [TextContent(type="text", text=json.dumps(await orch.find(arguments.get("prefix", "")), indent=2))]

        elif name == "picard_du":
            return [TextContent(type="text", text=json.dumps(await orch.du(), indent=2))]

        elif name == "picard_versions":
            return [TextContent(type="text", text=json.dumps(await orch.list_versions(arguments["path"]), indent=2))]

        elif name == "picard_rollback":
            m = await orch.rollback(arguments["path"], int(arguments["version"]))
            return [TextContent(type="text", text=json.dumps(
                {"status": "rolled_back", "path": m.path, "version": m.version, "size": m.original_size}))]

        elif name == "picard_trash":
            return [TextContent(type="text", text=json.dumps(await orch.deleted(), indent=2))]

        elif name == "picard_undelete":
            m = await orch.undelete(arguments["path"])
            return [TextContent(type="text", text=json.dumps(
                {"status": "restored", "path": m.path, "version": m.version, "size": m.original_size}))]

        elif name == "picard_purge":
            ok = await orch.purge(arguments["path"])
            return [TextContent(type="text", text=json.dumps(
                {"status": "purged" if ok else "not_found", "path": arguments["path"]}))]

        elif name == "picard_prune":
            keep = int(arguments["keep"])
            if keep < 1:
                return [TextContent(type="text", text="error: keep must be at least 1")]
            result = await orch.prune(arguments["path"], keep)
            return [TextContent(type="text", text=json.dumps({"path": arguments["path"], **result}))]

        elif name == "picard_rotate_key":
            version = orch.rotate_key(arguments["adapter"])
            return [TextContent(type="text", text=json.dumps(
                {"status": "rotated", "adapter": arguments["adapter"], "new_chunks_use_key_version": version}))]

        elif name == "picard_reseal":
            report = await orch.reseal(
                adapter=arguments.get("adapter") or None,
                path=arguments.get("path") or None,
                dry_run=bool(arguments.get("dry_run", False)),
            )
            return [TextContent(type="text", text=json.dumps(report, indent=2))]

        elif name == "picard_recover":
            result = await orch.recover(force=bool(arguments.get("force", False)))
            return [TextContent(type="text", text=json.dumps(result))]

        elif name == "picard_gc":
            report = await orch.gc(
                dry_run=bool(arguments.get("dry_run", True)),
                min_age=float(arguments.get("min_age", 3600)),
                adapter=arguments.get("adapter") or None,
            )
            return [TextContent(type="text", text=json.dumps(report, indent=2))]

        elif name == "picard_keyring_status":
            from picard.passphrase import keyring_available, passphrase_source
            return [TextContent(type="text", text=json.dumps({
                "passphrase_source": passphrase_source(index.path),
                "keyring_available": keyring_available(),
                "store_is_sealed": index.get_master_key_record() is not None,
                "index": index.path,
            }))]

        elif name == "picard_mkdir":
            path = arguments["path"]
            await orch.mkdir(path, parents=True)
            return [TextContent(type="text", text=json.dumps({"status": "created", "path": path}))]

        elif name == "picard_stat":
            path = arguments["path"]
            m = index.get_manifest_by_path(path)
            if m is None:
                return [TextContent(type="text", text=json.dumps({"error": "not found", "path": path}))]
            return [TextContent(type="text", text=json.dumps({
                "path": m.path,
                "type": m.file_type,
                "size": m.original_size,
                "version": m.version,
                "blocks": m.total_blocks,
                "mode": oct(m.mode),
                "mtime": m.mtime,
                "ctime": m.ctime,
                "parent": m.parent_path,
                "manifest_id": m.manifest_id,
            }))]

        elif name == "picard_tree":
            path = arguments.get("path", "/")
            tree = await orch.tree(path)
            return [TextContent(type="text", text=json.dumps(tree, indent=2))]

        elif name == "picard_verify":
            path = arguments["path"]
            report = await orch.verify(path)
            return [TextContent(type="text", text=json.dumps({
                "path": path,
                "ok": report.get("ok", False),
                "verified_chunks": report.get("verified_chunks", 0),
                "missing_chunks": report.get("missing_chunks", 0),
                "corrupt_blocks": report.get("corrupt_blocks", 0),
            }))]

        elif name == "picard_wizard":
            from picard.wizard import run_wizard
            from pathlib import Path as _Path
            url = arguments.get("url", "")
            if not url:
                return [TextContent(type="text", text="error: url is required")]
            dry_run = bool(arguments.get("dry_run", False))
            filename = arguments.get("filename") or None
            out_path, problems, code = await run_wizard(
                url, dry_run=dry_run, filename=filename
            )
            if problems:
                return [TextContent(type="text", text=json.dumps({
                    "status": "validation_failed",
                    "problems": problems,
                    "code": code,
                }))]
            result: dict = {"status": "ok", "code": code}
            if out_path:
                result["path"] = str(out_path)
                result["filename"] = out_path.name
            return [TextContent(type="text", text=json.dumps(result))]

        elif name == "picard_check_docs":
            from picard.adapter_docs_checker import check_adapters
            from pathlib import Path as _Path
            adapters_dir = _Path(__file__).parent / "adapters"
            adapter_name = arguments.get("adapter_name") or None
            check_all = bool(arguments.get("check_all", False))
            if not adapter_name and not check_all:
                return [TextContent(type="text", text='error: provide adapter_name or set check_all=true')]
            names = [adapter_name] if adapter_name else None
            results = await check_adapters(adapters_dir, names=names)
            summary: dict = {"changed": [], "new": [], "fetch_error": [], "unchanged": 0, "no_url": 0}
            for r in results:
                if r["status"] == "unchanged":
                    summary["unchanged"] += 1
                elif r["status"] == "no_url":
                    summary["no_url"] += 1
                elif r["status"] in summary:
                    summary[r["status"]].append({
                        "adapter": r["adapter"],
                        "url": r.get("url"),
                        "old_hash": r.get("old_hash"),
                        "new_hash": r.get("new_hash"),
                    })
            return [TextContent(type="text", text=json.dumps(summary, indent=2))]

        elif name == "picard_adapter_docs_status":
            import os as _os
            from collections import defaultdict as _dd
            top_n = int(arguments.get("top_n", 20))
            adapters_dir = _Path(__file__).parent / "adapters"
            needs_work: list[str] = []
            families: dict = _dd(list)
            for f in sorted(_os.listdir(adapters_dir)):
                if not f.endswith(".py") or f.startswith("__") or f == "base.py":
                    continue
                src = open(adapters_dir / f, encoding="utf-8", errors="ignore").read()
                if "_API_DOCS_URL" not in src:
                    needs_work.append(f)
                    families[f.split("_")[0]].append(f)
            top = sorted(families.items(), key=lambda x: -len(x[1]))[:top_n]
            return [TextContent(type="text", text=json.dumps({
                "total_missing": len(needs_work),
                "top_families": [{"family": k, "count": len(v), "example": v[0]} for k, v in top],
            }))]

        else:
            return [TextContent(type="text", text=f"error: unknown tool '{name}'")]

    except Exception as e:
        return [TextContent(type="text", text=f"error: {type(e).__name__}: {e}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def run():
    asyncio.run(main())


if __name__ == "__main__":
    run()
