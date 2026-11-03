"""CLI — ``picard put / get / ls / rm / demo``.

A thin shell over the orchestrator that wires up adapters, index,
and passphrase handling.  Reads ``~/.picard/config.toml`` for
adapter configuration; falls back to a single filesystem adapter.
"""

from __future__ import annotations

import asyncio
import json as json_mod
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich import box

from picard.adapters.filesystem import FilesystemAdapter
from picard.config import (
    DEFAULT_CONFIG_PATH,
    default_index_path,
    default_store_dir,
    load_config,
    resolve_params,
)
from picard.index import Index
from picard.keys import KeyRing, load_master_key, open_key_ring
from picard.orchestrator import Orchestrator
from picard.raid import RaidLevel, RaidPool
from picard.registry import get_adapter_class, instantiate, list_adapter_types
from picard import __version__
from picard.scatter import build_from_profile, list_profiles, resolve_profile


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"picard {__version__}")
        raise typer.Exit()


_TERMS_PATH = Path.home() / ".picard" / "terms_accepted"

_TERMS_NOTICE = """\

PICARD requires acceptance of its Terms of Use before first run.

Key points:
  1. Use only on systems, accounts, and infrastructure you own or have
     explicit written authorization to access.
  2. Using PICARD to break any law or platform Terms of Service voids
     acceptable use; you are entirely on your own.
  3. You indemnify the authors for all consequences of your use.

Full terms: TERMS.md
            https://github.com/neitzert/picard/blob/main/TERMS.md

To accept and continue, add --accept-terms to your command:
  picard --accept-terms <command>

To accept for one invocation (CI / scripted use):
  PICARD_ACCEPT_TERMS=1 picard <command>
"""


def _terms_accepted() -> bool:
    if os.environ.get("PICARD_ACCEPT_TERMS"):
        return True
    return _TERMS_PATH.exists()


def _record_acceptance() -> None:
    from datetime import datetime, timezone
    _TERMS_PATH.parent.mkdir(parents=True, exist_ok=True)
    _TERMS_PATH.write_text(
        datetime.now(timezone.utc).isoformat() + "\n",
        encoding="utf-8",
    )


app = typer.Typer(
    name="picard",
    help="Scatter encrypted data across protocol gaps.",
    add_completion=False,
)


@app.callback()
def _main(
    version: bool = typer.Option(
        False, "--version", "-V", callback=_version_callback,
        is_eager=True, help="Show version and exit.",
    ),
    accept_terms: bool = typer.Option(
        False, "--accept-terms",
        help="Accept the terms of use (see TERMS.md). Stored permanently on this machine.",
    ),
) -> None:
    if not _terms_accepted():
        if accept_terms:
            _record_acceptance()
        else:
            err_console.print(_TERMS_NOTICE)
            raise typer.Exit(2)

console = Console()
err_console = Console(stderr=True)

_DEFAULT_STORE = default_store_dir()
_DEFAULT_DB = default_index_path()
_ADAPTERS_DIR = Path(__file__).parent / "adapters"


@contextmanager
def _handle_errors():
    """Catch common orchestrator exceptions and present clean CLI errors."""
    try:
        yield
    except typer.Exit:
        raise
    except (FileNotFoundError, OSError, ValueError, LookupError, IndexError) as e:
        err_console.print(f"[red]error:[/red] {e}")
        raise typer.Exit(1)
    except PermissionError as e:
        err_console.print(f"[red]error:[/red] permission denied: {e}")
        raise typer.Exit(1)


def _get_passphrase(db_path=None) -> str:
    """The data passphrase: PICARD_PASSPHRASE, then the system keyring, then a prompt."""
    import getpass

    from picard.passphrase import get_passphrase

    pp = get_passphrase(db_path if db_path is not None else _DEFAULT_DB)
    if not pp:
        pp = getpass.getpass("Passphrase: ")
    if not pp:
        typer.echo("passphrase must not be empty", err=True)
        raise typer.Exit(1)
    return pp


def _adapters_from_config(store_dir: Path) -> list:
    """Adapters from config.toml (RAID pools applied), or the filesystem store."""
    from picard.runtime import build_adapters

    return build_adapters(
        load_config(), store_dir,
        warn=lambda m: err_console.print(f"[yellow]warning:[/yellow] {m}"),
    )


def _make_orchestrator(
    store_dir: Path = _DEFAULT_STORE,
    db_path: Path = _DEFAULT_DB,
    keyfile: Path | None = None,
    passphrase: str | None = None,
    profile_name: str | None = None,
    index_passphrase: str | None = None,
) -> Orchestrator:
    from picard.journal import Journal

    db_path.parent.mkdir(parents=True, exist_ok=True)
    adapters = _adapters_from_config(store_dir)
    idx_pp = index_passphrase or os.environ.get("PICARD_INDEX_PASSPHRASE") or None
    index = Index(db_path, passphrase=idx_pp)
    journal = Journal(index.connection, write_lock=index.write_lock)

    if profile_name:
        cfg = load_config()
        profile = resolve_profile(profile_name, cfg.scatter_profiles)
        adapters = build_from_profile(profile, adapters)

    key_ring = None
    if keyfile or passphrase:
        key_ring = open_key_ring(index, passphrase=passphrase, keyfile=keyfile)

    from picard.config import orchestrator_options
    return Orchestrator(
        adapters, index, key_ring=key_ring, journal=journal,
        **orchestrator_options(),
    )


def _warn_pending(orch) -> None:
    """Say so when a backend left deleted chunks behind (they are queued, not lost)."""
    pending = orch.pending_deletes()
    if pending:
        err_console.print(
            f"[yellow]warning:[/yellow] {pending} chunk(s) could not be deleted from their backend yet "
            f"and are queued; `picard recover` retries them."
        )


def _spinner(description: str):
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=err_console,
        disable=not err_console.is_terminal,
    )


@app.command()
def put(
    file: Path = typer.Argument(..., help="Local file to store."),
    virtual_path: str = typer.Option(
        "", "--as", "-a", help="Virtual path (default: filename)."
    ),
    keyfile: Path = typer.Option(
        None, "--keyfile", "-k", help="Key file for sub-key derivation."
    ),
    profile: str = typer.Option(
        None, "--profile", "-p", help="Scatter profile (quiet/resilient/speed/paranoid or custom)."
    ),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Encrypt and scatter a file."""
    if not file.is_file():
        typer.echo(f"not a file: {file}", err=True)
        raise typer.Exit(1)
    with _handle_errors():
        vpath = virtual_path or file.name
        pp = _get_passphrase(db_path)
        orch = _make_orchestrator(store_dir, db_path, keyfile=keyfile, passphrase=pp, profile_name=profile)
        file_size = file.stat().st_size
        block_size = orch._block_size

        async def _do_put():
            if file_size > block_size:
                async def _file_stream():
                    with open(file, "rb") as fh:
                        while True:
                            chunk = fh.read(block_size)
                            if not chunk:
                                break
                            yield chunk
                return await orch.put_stream(vpath, _file_stream(), pp, size_hint=file_size)
            return await orch.put(vpath, file.read_bytes(), pp)

        with _spinner("Encrypting and scattering...") as progress:
            progress.add_task("Encrypting and scattering...", total=None)
            manifest = asyncio.run(_do_put())
        console.print(
            f"stored {vpath}  ({manifest.total_blocks} blocks, "
            f"{manifest.total_chunks} chunks, manifest={manifest.manifest_id})"
        )


@app.command()
def get(
    virtual_path: str = typer.Argument(..., help="Virtual path to retrieve."),
    output: Path = typer.Option(
        None, "--out", "-o", help="Write to file (default: stdout)."
    ),
    keyfile: Path = typer.Option(
        None, "--keyfile", "-k", help="Key file for sub-key derivation."
    ),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Retrieve and decrypt a file."""
    with _handle_errors():
        pp = _get_passphrase(db_path)
        orch = _make_orchestrator(store_dir, db_path, keyfile=keyfile, passphrase=pp)
        with _spinner("Fetching and decrypting...") as progress:
            progress.add_task("Fetching and decrypting...", total=None)
            data = asyncio.run(orch.get(virtual_path, pp))
        if output:
            output.write_bytes(data)
            console.print(f"written to {output}")
        else:
            sys.stdout.buffer.write(data)


@app.command(name="ls")
def list_files(
    path: str = typer.Argument("", help="Directory path to list (default: all)."),
    as_json: bool = typer.Option(False, "--json", help="Output as JSON."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """List stored virtual paths."""
    orch = _make_orchestrator(store_dir, db_path)
    idx = orch._index
    if path:
        entries = idx.list_children_with_metadata(path)
    else:
        summaries = idx.list_file_summaries()
        entries = [
            {"path": s["path"], "type": s.get("file_type", "regular"),
             "size": s["original_size"]}
            for s in summaries
        ]
    if as_json:
        out = [
            {"path": e["path"], "type": e.get("type", "regular"),
             "size": e.get("size", e.get("original_size", 0)),
             "version": e.get("version", 1)}
            for e in entries
        ]
        typer.echo(json_mod.dumps(out, indent=2))
        return
    if not entries:
        typer.echo("(empty)")
        return
    for e in entries:
        p = e["path"]
        ft = e.get("type", "regular")
        if ft == "directory":
            console.print(f"[blue]{p}/[/blue]")
        elif ft == "symlink":
            m = idx.get_manifest_by_path(p)
            target = m.symlink_target if m else "?"
            console.print(f"[cyan]{p}[/cyan] -> [dim]{target}[/dim]")
        else:
            console.print(p)


@app.command()
def rm(
    virtual_path: str = typer.Argument(..., help="Virtual path to remove."),
    keep_history: bool = typer.Option(
        False, "--keep-history",
        help="Hide the file but keep its versions so it can be undeleted.",
    ),
    purge: bool = typer.Option(
        False, "--purge", help="Delete every version and free the space.",
    ),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Delete a file (see rm_mode in the config; --keep-history / --purge override it)."""
    if keep_history and purge:
        typer.echo("choose one of --keep-history and --purge", err=True)
        raise typer.Exit(2)
    mode = "tombstone" if keep_history else "purge" if purge else None
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        removed = asyncio.run(orch.rm(virtual_path, mode=mode))
        if removed:
            kept = (mode or orch.rm_mode) == "tombstone"
            suffix = " (history kept, `picard undelete` restores it)" if kept else ""
            typer.echo(f"removed {virtual_path}{suffix}")
            _warn_pending(orch)
        else:
            typer.echo(f"not found: {virtual_path}", err=True)
            raise typer.Exit(1)


@app.command()
def trash(
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """List files hidden by `rm --keep-history` that can still be undeleted."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        rows = asyncio.run(orch.deleted())
        if not rows:
            typer.echo("nothing deleted")
            return
        for r in rows:
            back = (f"v{r['last_version']}, {r['last_size']} bytes"
                    if r["last_version"] else "history purged")
            typer.echo(f"{r['path']}\t{r['deleted_at']}\t{back}")


@app.command()
def undelete(
    virtual_path: str = typer.Argument(..., help="Deleted path to bring back."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Restore a file hidden by `rm --keep-history`."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        try:
            m = asyncio.run(orch.undelete(virtual_path))
        except (FileNotFoundError, FileExistsError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(1)
        typer.echo(f"restored {virtual_path} (version {m.version})")


@app.command(name="purge")
def purge_cmd(
    virtual_path: str = typer.Argument(..., help="Path to delete permanently, history included."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Permanently delete a path with every version and free its space."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        if not asyncio.run(orch.purge(virtual_path)):
            typer.echo(f"nothing to purge at {virtual_path}", err=True)
            raise typer.Exit(1)
        typer.echo(f"purged {virtual_path}")
        _warn_pending(orch)


@app.command()
def prune(
    virtual_path: str = typer.Argument(..., help="Path whose old versions to drop."),
    keep: int = typer.Option(..., "--keep", "-n", min=1, help="Newest versions to keep."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Keep only the newest N versions of a path and free the rest."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        result = asyncio.run(orch.prune(virtual_path, keep))
        typer.echo(
            f"removed {result['removed_versions']} versions, freed {result['freed_chunks']} chunks"
        )


@app.command()
def info(
    virtual_path: str = typer.Argument(..., help="Virtual path to inspect."),
    as_json: bool = typer.Option(False, "--json", help="Output as JSON."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Show detailed info about a stored file."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        result = asyncio.run(orch.info(virtual_path))
        if as_json:
            typer.echo(json_mod.dumps(result, indent=2))
            return
        console.print(f"[dim]Path:[/dim]           {result['path']}")
        console.print(f"[dim]Manifest ID:[/dim]    {result['manifest_id']}")
        console.print(f"[dim]Original size:[/dim]  {result['original_size']} bytes")
        console.print(f"[dim]Block size:[/dim]     {result['block_size']} bytes")
        console.print(f"[dim]Blocks:[/dim]         {result['total_blocks']}")
        console.print(f"[dim]Chunks:[/dim]         {result['total_chunks']}")
        console.print(f"[dim]Stored bytes:[/dim]   {result['total_chunk_bytes']}")
        console.print(f"[dim]Created:[/dim]        {result['created_at']}")
        if result.get("plaintext_hash"):
            console.print(f"[dim]SHA-256:[/dim]        {result['plaintext_hash']}")
        console.print(f"[dim]All stored:[/dim]     {result['all_stored']}")
        if result["adapter_distribution"]:
            console.print("[dim]Adapters:[/dim]")
            for name, count in result["adapter_distribution"].items():
                console.print(f"  {name}: {count} chunks")


@app.command()
def verify(
    virtual_path: str = typer.Argument(..., help="Virtual path to verify."),
    keyfile: Path = typer.Option(
        None, "--keyfile", "-k", help="Key file for sub-key derivation."
    ),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Verify integrity of all chunks for a stored file."""
    with _handle_errors():
        pp = None
        if keyfile:
            pp = _get_passphrase(db_path)
        orch = _make_orchestrator(store_dir, db_path, keyfile=keyfile, passphrase=pp)
        with _spinner("Verifying chunks...") as progress:
            progress.add_task("Verifying chunks...", total=None)
            report = asyncio.run(orch.verify(virtual_path))
        typer.echo(f"Verify: {report['path']}")
        typer.echo(f"  Blocks: {report['total_blocks']}, Chunks: {report['total_chunks']}")
        typer.echo(f"  Verified: {report['verified_chunks']}")
        if report["missing_chunks"]:
            typer.echo(f"  MISSING:  {report['missing_chunks']}", err=True)
        if report["corrupt_blocks"]:
            typer.echo(f"  CORRUPT:  {report['corrupt_blocks']}", err=True)
        for err in report["errors"]:
            typer.echo(f"  ! {err}", err=True)
        if report["ok"]:
            console.print("  [bold green]OK[/bold green]")
        else:
            raise typer.Exit(1)


@app.command(name="export")
def export_cmd(
    virtual_path: str = typer.Argument(..., help="Virtual path to export."),
    output: Path = typer.Option(
        None, "--out", "-o", help="Write bundle to file."
    ),
    keyfile: Path = typer.Option(
        None, "--keyfile", "-k", help="Key file."
    ),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Export an encrypted manifest bundle for sharing."""
    with _handle_errors():
        from picard.bundle import export_bundle

        pp = _get_passphrase(db_path)
        orch = _make_orchestrator(store_dir, db_path, keyfile=keyfile, passphrase=pp)
        mk = orch._key_ring.master  # the master the store was sealed with, so the bundle's salt is real
        manifest = orch._index.get_manifest_by_path(virtual_path)
        if manifest is None:
            typer.echo(f"not found: {virtual_path}", err=True)
            raise typer.Exit(1)
        bundle_str = export_bundle(manifest, mk, key_ring=orch._key_ring)
        if output:
            output.write_text(bundle_str, encoding="utf-8")
            typer.echo(f"bundle written to {output}")
        else:
            typer.echo(bundle_str)


@app.command(name="import")
def import_cmd(
    bundle_file: Path = typer.Argument(..., help="Bundle file to import."),
    keyfile: Path = typer.Option(
        None, "--keyfile", "-k", help="Key file."
    ),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Import a manifest bundle from another PICARD instance."""
    with _handle_errors():
        from picard.bundle import import_bundle

        bundle_str = bundle_file.read_text(encoding="utf-8")
        pp = _get_passphrase(db_path)
        manifest, adapter_hints, key_versions = import_bundle(
            bundle_str, passphrase=pp, keyfile=keyfile
        )
        orch = _make_orchestrator(store_dir, db_path)
        orch._index.save_manifest(manifest)
        typer.echo(f"imported {manifest.path} (manifest={manifest.manifest_id})")
        typer.echo(f"  {manifest.total_blocks} blocks, {manifest.total_chunks} chunks")
        if adapter_hints:
            typer.echo("  adapters needed:")
            for name, count in adapter_hints.items():
                typer.echo(f"    {name}: {count} chunks")


@app.command()
def cp(
    src: str = typer.Argument(..., help="Source virtual path."),
    dst: str = typer.Argument(..., help="Destination virtual path."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Copy a virtual file to a new path."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        asyncio.run(orch.cp(src, dst))
        typer.echo(f"copied {src} -> {dst}")


@app.command()
def mv(
    src: str = typer.Argument(..., help="Source virtual path."),
    dst: str = typer.Argument(..., help="Destination virtual path."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Rename a virtual file."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        asyncio.run(orch.mv(src, dst))
        typer.echo(f"moved {src} -> {dst}")


@app.command()
def du(
    as_json: bool = typer.Option(False, "--json", help="Output as JSON."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Show storage usage summary."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        result = asyncio.run(orch.du())
        if as_json:
            typer.echo(json_mod.dumps(result, indent=2))
            return
        typer.echo(f"Files:   {result['total_files']}")
        typer.echo(f"Chunks:  {result['total_chunks']}")
        typer.echo(f"Bytes:   {result['total_bytes']}")
        if result["adapters"]:
            typer.echo("Per adapter:")
            for name, stats in result["adapters"].items():
                line = f"  {name}: {stats['chunk_count']} chunks, {stats['bytes']} bytes"
                cap = stats.get("capacity", {})
                if cap.get("free_bytes") is not None:
                    free_mb = cap["free_bytes"] / (1024 * 1024)
                    line += f" (free: {free_mb:.0f} MiB)"
                typer.echo(line)


_HARDWARE_VULNERABILITY_ADAPTERS = {"rowhammer", "halfdouble", "throwhammer", "cpu-cache"}
_UNCONVENTIONAL_SUBSTRATE_ADAPTERS = {"mempool", "latency", "icmp-inflight", "proc-mem", "thermal", "hdd-smart", "sip-registrar", "sip-presence", "turn", "rtp-inflight"}


@app.command()
def adapters(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show constructor params."),
    as_json: bool = typer.Option(False, "--json", help="Output as JSON."),
) -> None:
    """List all registered adapter types."""
    types = list_adapter_types()
    if as_json:
        typer.echo(json_mod.dumps(sorted(types), indent=2))
        return
    table = Table(
        title=f"Registered Adapters ({len(types)})",
        box=box.SIMPLE,
    )
    table.add_column("Name", style="bold")
    table.add_column("Notes", style="dim")
    if verbose:
        table.add_column("Class")
        table.add_column("Params")
    for t in sorted(types):
        if t in _HARDWARE_VULNERABILITY_ADAPTERS:
            note = "[red]EXPERIMENTAL: hardware vulnerability[/red]"
        elif t in _UNCONVENTIONAL_SUBSTRATE_ADAPTERS:
            note = "[red]EXPERIMENTAL: unconventional substrate[/red]"
        else:
            note = ""
        if verbose:
            try:
                cls = get_adapter_class(t)
                import inspect
                sig = inspect.signature(cls.__init__)
                params = [p for p in sig.parameters if p != "self"]
                table.add_row(t, note, cls.__name__, ", ".join(params))
            except Exception:
                table.add_row(t, note, "?", "")
        else:
            table.add_row(t, note)
    console.print(table)


@app.command(name="profiles")
def scatter_profiles_cmd(
    as_json: bool = typer.Option(False, "--json", help="Output as JSON."),
) -> None:
    """List available scatter profiles."""
    cfg = load_config()
    profiles = list_profiles(cfg.scatter_profiles)
    if as_json:
        data = [
            {
                "name": p.name,
                "raid_level": p.raid_level,
                "description": p.description,
                "adapter_tags": p.adapter_tags,
                "adapter_names": p.adapter_names,
            }
            for p in profiles
        ]
        typer.echo(json_mod.dumps(data, indent=2))
        return
    table = Table(
        title=f"Scatter Profiles ({len(profiles)})",
        box=box.SIMPLE,
    )
    table.add_column("Name", style="bold")
    table.add_column("RAID")
    table.add_column("Description")
    for p in profiles:
        raid = p.raid_level.upper().replace("RAID", "RAID ")
        if p.raid_level == "erasure":
            raid = f"Erasure RS({p.erasure_k},{p.erasure_m})"
        table.add_row(p.name, raid, p.description)
    console.print(table)
    console.print(f"\nUse: picard put --profile <name> <file>")


@app.command()
def demo(
    file: Path = typer.Argument(None, help="File to scatter (default: built-in sample)."),
    adapter_count: int = typer.Option(0, "--adapters", "-n", help="Number of adapters (0=all available)."),
) -> None:
    """Scatter a file across every available protocol adapter.

    The absurd proof-of-concept: one file, 200+ protocols, zero network calls.
    Uses in-memory adapter instances that simulate each protocol's behavior.
    """
    asyncio.run(_demo_async(file, adapter_count))


async def _demo_async(file: Path | None, adapter_count: int) -> None:
    from picard.adapters.memory import MemoryAdapter

    if file and file.is_file():
        data = file.read_bytes()
        name = file.name
    else:
        data = (
            b"PICARD PROOF OF CONCEPT\n"
            b"======================\n\n"
            b"This data was encrypted with AES-256-GCM, chunked,\n"
            b"and scattered across every protocol adapter PICARD knows.\n\n"
            b"If you are reading this, the reassembly worked.\n"
            b"Protocol-agnostic. Experimental. Research only.\n"
        )
        name = "picard-demo.txt"

    all_types = list_adapter_types()
    if adapter_count > 0:
        all_types = all_types[:adapter_count]

    console.print(f"\n{'='*70}")
    console.print(f"  [bold]PICARD[/bold] — Protocol-Introspecting Chunk Adapter for Resilient Data")
    console.print(f"{'='*70}")
    console.print(f"\n  Payload:     {name} ({len(data)} bytes)")
    console.print(f"  Adapters:    {len(all_types)} protocols")
    console.print(f"  Encryption:  AES-256-GCM + Argon2id KDF")
    console.print(f"  Chunking:    HKDF-SHA256 sub-keys per adapter")

    adapters = [MemoryAdapter(name=t) for t in all_types]

    if len(data) < len(adapters):
        pad_line = b"\nProtocol security > platform security. " * (len(adapters) // 40 + 1)
        data = data + pad_line[: len(adapters) - len(data)]

    passphrase = "picard-demo-passphrase-not-secret"
    index = Index(":memory:")
    orch = Orchestrator(adapters, index, block_size=1)

    console.print(f"\n  Scattering...\n")
    with _spinner("Scattering across adapters...") as progress:
        progress.add_task("Scattering across adapters...", total=None)
        manifest = await orch.put(name, data, passphrase)

    chunk_map: list[tuple[int, int, str]] = []
    for block in manifest.blocks:
        for cr in block.chunks:
            chunk_map.append((block.block_index, cr.chunk_index, cr.adapter_name))

    protocols_used = sorted(set(name for _, _, name in chunk_map))

    typer.echo(f"  {'Block':>5}  {'Chunk':>5}  Protocol")
    typer.echo(f"  {'─'*5}  {'─'*5}  {'─'*50}")
    for bi, ci, aname in chunk_map:
        typer.echo(f"  {bi:>5}  {ci:>5}  {aname}")

    console.print(f"\n  Scattered {manifest.total_chunks} chunks across {len(protocols_used)} protocols.")
    console.print(f"\n  Reassembling...\n")

    with _spinner("Reassembling...") as progress:
        progress.add_task("Reassembling...", total=None)
        recovered = await orch.get(name, passphrase)
    ok = recovered == data

    if ok:
        console.print(f"  [bold green]✓[/bold green] Reassembly successful — {len(recovered)} bytes, SHA-256 verified.")
    else:
        console.print(f"  [bold red]✗[/bold red] Reassembly FAILED.", highlight=False)
        raise typer.Exit(1)

    report = await orch.verify(name)
    console.print(f"  [bold green]✓[/bold green] Integrity check: {report['verified_chunks']}/{report['total_chunks']} chunks verified.")

    console.print(f"\n{'='*70}")
    console.print(f"  [bold]STORAGE SURFACE REPORT[/bold]")
    console.print(f"{'='*70}")
    console.print(f"\n  Protocol endpoints used for this file:\n")
    for i, proto in enumerate(protocols_used, 1):
        typer.echo(f"  {i:>4}. {proto}")

    console.print(f"\n  Total protocols: {len(protocols_used)}")
    console.print(f"  Total chunks:    {manifest.total_chunks}")
    console.print(f"  All endpoints required for reconstruction.")
    console.print(f"\n  [bold]Protocol fields as storage substrate.[/bold]")
    console.print(f"{'='*70}\n")


@app.command(name="scatter-report")
def scatter_report(
    virtual_path: str = typer.Argument(..., help="Virtual path to report on."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Show the storage surface map for a stored file."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        result = asyncio.run(orch.info(virtual_path))

        typer.echo(f"\nScatter Report: {result['path']}")
        typer.echo(f"{'─'*60}")
        typer.echo(f"  Original size:  {result['original_size']} bytes")
        typer.echo(f"  Blocks:         {result['total_blocks']}")
        typer.echo(f"  Total chunks:   {result['total_chunks']}")
        typer.echo(f"  Stored bytes:   {result['total_chunk_bytes']}")
        typer.echo(f"  SHA-256:        {result['plaintext_hash']}")

        dist = result["adapter_distribution"]
        typer.echo(f"\n  Protocols touched ({len(dist)}):")
        for name, count in sorted(dist.items()):
            typer.echo(f"    {name:30s}  {count} chunks")

        typer.echo(f"\n  Distributed across {len(dist)} protocols; all required for reconstruction.")
        typer.echo(f"  Missing any single chunk renders the file unrecoverable.\n")


@app.command()
def init() -> None:
    """Create a default ~/.picard/config.toml."""
    from picard.config import init_config
    try:
        path = init_config()
        typer.echo(f"Created {path}")
        typer.echo(f"Edit it to add adapters, then run: picard adapters")
    except FileExistsError:
        typer.echo(f"Config already exists: {DEFAULT_CONFIG_PATH}")
        raise typer.Exit(1)


@app.command()
def web(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind address."),
    port: int = typer.Option(8471, "--port", "-p", help="Port."),
    no_open: bool = typer.Option(False, "--no-open", help="Do not open a browser."),
) -> None:
    """Launch the PICARD web dashboard (opens the one-time login URL)."""
    import threading
    import webbrowser
    from picard.web import login_url, serve
    if not no_open:
        threading.Timer(1.5, webbrowser.open, args=(login_url(host, port),)).start()
    serve(host=host, port=port)


@app.command(name="webdav")
def webdav_cmd(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind address."),
    port: int = typer.Option(8472, "--port", "-p", help="Port."),
    passphrase: str = typer.Option("", "--passphrase", envvar="PICARD_PASSPHRASE", help="Encryption passphrase."),
    index_passphrase: str = typer.Option("", "--index-passphrase", envvar="PICARD_INDEX_PASSPHRASE", help="Index encryption passphrase."),
    read_only: bool = typer.Option(False, "--read-only", help="Mount as read-only."),
) -> None:
    """Start a WebDAV server for native OS file manager access."""
    from picard.webdav_server import serve_webdav
    mode = " (read-only)" if read_only else ""
    typer.echo(f"PICARD WebDAV → http://{host}:{port}{mode}")
    serve_webdav(host=host, port=port, passphrase=passphrase,
                 index_passphrase=index_passphrase or None, read_only=read_only)


@app.command()
def mkdir(
    virtual_path: str = typer.Argument(..., help="Directory path to create."),
    parents: bool = typer.Option(False, "-p", "--parents", help="Create parent directories."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Create a virtual directory."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        asyncio.run(orch.mkdir(virtual_path, parents=parents))
        typer.echo(f"mkdir {virtual_path}")


@app.command(name="stat")
def stat_cmd(
    virtual_path: str = typer.Argument(..., help="Path to stat."),
    as_json: bool = typer.Option(False, "--json", help="Output as JSON."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Show filesystem metadata for a path."""
    orch = _make_orchestrator(store_dir, db_path)
    m = orch._index.get_manifest_by_path(virtual_path)
    if m is None:
        typer.echo(f"not found: {virtual_path}", err=True)
        raise typer.Exit(1)
    if as_json:
        data = {
            "path": m.path,
            "type": m.file_type,
            "mode": oct(m.mode),
            "size": m.original_size,
            "version": m.version,
            "uid": m.uid,
            "gid": m.gid,
            "mtime": m.mtime,
            "ctime": m.ctime,
            "atime": m.atime,
            "manifest_id": m.manifest_id,
        }
        if m.file_type == "symlink":
            data["symlink_target"] = m.symlink_target
        typer.echo(json_mod.dumps(data, indent=2))
        return
    console.print(f"[dim]  Path:[/dim]    {m.path}")
    console.print(f"[dim]  Type:[/dim]    {m.file_type}")
    console.print(f"[dim]  Mode:[/dim]    {oct(m.mode)}")
    console.print(f"[dim]  Size:[/dim]    {m.original_size}")
    console.print(f"[dim]  Version:[/dim] {m.version}")
    console.print(f"[dim]  UID/GID:[/dim] {m.uid}/{m.gid}")
    console.print(f"[dim]  mtime:[/dim]   {m.mtime}")
    console.print(f"[dim]  ctime:[/dim]   {m.ctime}")
    if m.file_type == "symlink":
        console.print(f"[dim]  Target:[/dim]  {m.symlink_target}")


@app.command()
def tree(
    virtual_path: str = typer.Argument("/", help="Root path for tree."),
    as_json: bool = typer.Option(False, "--json", help="Output as JSON."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Show directory tree."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        result = asyncio.run(orch.tree(virtual_path))
        if as_json:
            typer.echo(json_mod.dumps(result, indent=2))
            return
        _print_tree_rich(result, "")


def _print_tree_rich(node: dict, prefix: str, is_last: bool = True) -> None:
    name = node["path"].rsplit("/", 1)[-1] or "/"
    if not prefix:
        if "children" in node:
            console.print(f"[blue]{name}/[/blue]")
        else:
            console.print(name)
    else:
        connector = "└── " if is_last else "├── "
        if "children" in node:
            console.print(f"{prefix}{connector}[blue]{name}/[/blue]")
        else:
            console.print(f"{prefix}{connector}{name}")
    children = node.get("children", [])
    for i, child in enumerate(children):
        child_is_last = i == len(children) - 1
        if prefix:
            ext = "    " if is_last else "│   "
        else:
            ext = ""
        _print_tree_rich(child, prefix + ext, child_is_last)


@app.command()
def find(
    pattern: str = typer.Argument("", help="Prefix to search for."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Find paths matching a prefix."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        if pattern:
            paths = asyncio.run(orch.find(pattern))
        else:
            paths = asyncio.run(orch.ls())
        for p in paths:
            typer.echo(p)


@app.command()
def touch(
    virtual_path: str = typer.Argument(..., help="Path to touch."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Create an empty file or update timestamps."""
    with _handle_errors():
        from datetime import datetime, timezone

        orch = _make_orchestrator(store_dir, db_path)
        m = orch._index.get_manifest_by_path(virtual_path)
        now = datetime.now(timezone.utc).isoformat()
        if m:
            orch._index.update_manifest_metadata(m.manifest_id, mtime=now, atime=now)
            typer.echo(f"touched {virtual_path}")
        else:
            pp = _get_passphrase(db_path)
            asyncio.run(orch.put(virtual_path, b"", pp))
            typer.echo(f"created {virtual_path}")


@app.command()
def ln(
    target: str = typer.Argument(..., help="Target path."),
    link: str = typer.Argument(..., help="Link path to create."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Create a symbolic link."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        asyncio.run(orch.symlink(link, target))
        typer.echo(f"{link} -> {target}")


@app.command()
def head(
    virtual_path: str = typer.Argument(..., help="Path to read."),
    bytes_count: int = typer.Option(1024, "-c", "--bytes", help="Number of bytes."),
    keyfile: Path = typer.Option(None, "--keyfile", "-k"),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Read the first N bytes of a file."""
    with _handle_errors():
        pp = _get_passphrase(db_path)
        orch = _make_orchestrator(store_dir, db_path, keyfile=keyfile, passphrase=pp)
        data = asyncio.run(orch.read_range(virtual_path, 0, bytes_count, pp))
        sys.stdout.buffer.write(data)


@app.command()
def tail(
    virtual_path: str = typer.Argument(..., help="Path to read."),
    bytes_count: int = typer.Option(1024, "-c", "--bytes", help="Number of bytes."),
    keyfile: Path = typer.Option(None, "--keyfile", "-k"),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Read the last N bytes of a file."""
    with _handle_errors():
        pp = _get_passphrase(db_path)
        orch = _make_orchestrator(store_dir, db_path, keyfile=keyfile, passphrase=pp)

        async def _do_tail():
            result = await orch.info(virtual_path)
            size = result["original_size"]
            offset = max(0, size - bytes_count)
            return await orch.read_range(virtual_path, offset, bytes_count, pp)

        data = asyncio.run(_do_tail())
        sys.stdout.buffer.write(data)


@app.command(name="fsck")
def fsck_cmd(
    keyfile: Path = typer.Option(None, "--keyfile", "-k"),
    no_digests: bool = typer.Option(False, "--no-digests", help="Skip digest verification."),
    as_json: bool = typer.Option(False, "--json", help="Output as JSON."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Check filesystem integrity."""
    with _handle_errors():
        from picard.fsck import fsck as _fsck

        pp = None
        if keyfile:
            pp = _get_passphrase(db_path)
        orch = _make_orchestrator(store_dir, db_path, keyfile=keyfile, passphrase=pp)
        with _spinner("Checking filesystem integrity...") as progress:
            progress.add_task("Checking filesystem integrity...", total=None)
            report = asyncio.run(_fsck(
                orch._index, orch._adapters,
                verify_digests=not no_digests,
                key_ring=orch._key_ring,
            ))
        if as_json:
            data = {
                "total_manifests": report.total_manifests,
                "total_blocks": report.total_blocks,
                "total_chunks": report.total_chunks,
                "verified_chunks": report.verified_chunks,
                "missing_chunks": report.missing_chunks,
                "corrupt_blocks": report.corrupt_blocks,
                "orphan_chunks": report.orphan_chunks,
                "directory_errors": report.directory_errors,
                "symlink_errors": report.symlink_errors,
                "version_gaps": report.version_gaps,
                "journal_incomplete": report.journal_incomplete,
                "errors": report.errors,
                "ok": report.ok,
            }
            typer.echo(json_mod.dumps(data, indent=2))
            return
        console.print(f"fsck: {report.total_manifests} manifests, "
                       f"{report.total_blocks} blocks, {report.total_chunks} chunks")
        console.print(f"  Verified:    {report.verified_chunks}")
        if report.missing_chunks:
            console.print(f"  [red]Missing:     {report.missing_chunks}[/red]")
        if report.corrupt_blocks:
            console.print(f"  [red]Corrupt:     {report.corrupt_blocks}[/red]")
        if report.directory_errors:
            console.print(f"  [red]Dir errors:  {report.directory_errors}[/red]")
        if report.symlink_errors:
            console.print(f"  [red]Link errors: {report.symlink_errors}[/red]")
        if report.journal_incomplete:
            console.print(f"  [yellow]Journal:     {report.journal_incomplete} incomplete[/yellow]")
        for err in report.errors:
            console.print(f"  [red]![/red] {err}")
        if report.ok:
            console.print("  [bold green]OK[/bold green] — no errors found")
        else:
            raise typer.Exit(1)


@app.command()
def log(
    virtual_path: str = typer.Argument(..., help="Path to show history for."),
    as_json: bool = typer.Option(False, "--json", help="Output as JSON."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Show version history for a path."""
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        versions = asyncio.run(orch.list_versions(virtual_path))
        if as_json:
            typer.echo(json_mod.dumps(versions, indent=2))
            return
        if not versions:
            typer.echo(f"no versions for {virtual_path}")
            return
        for v in versions:
            typer.echo(f"  v{v['version']}  {v['created_at']}  "
                       f"{v['original_size']} bytes  {v['manifest_id'][:12]}...")


@app.command(name="recover")
def recover_cmd(
    force: bool = typer.Option(
        False, "--force",
        help="Also clean operations whose owning process still exists (only if you know it is stuck).",
    ),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Clean up after interrupted writes and retry chunk deletions that failed.

    Safe to run while other writes are in progress: operations that are still running are skipped.
    """
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        result = asyncio.run(orch.recover(force=force))
        typer.echo(f"Recovered {result['recovered']} incomplete operations")
        if result.get("skipped_in_flight"):
            typer.echo(f"Skipped {result['skipped_in_flight']} still running (use --force to override)")
        typer.echo(f"Cleaned {result['cleaned_chunks']} orphan chunks")
        if result.get("failed_chunks"):
            typer.echo(
                f"{result['failed_chunks']} chunks could not be deleted (backend unavailable?); "
                f"run recover again later",
                err=True,
            )


@app.command(name="gc")
def gc_cmd(
    delete: bool = typer.Option(False, "--delete", help="Actually delete. Without it, only report."),
    min_age: float = typer.Option(3600.0, "--min-age", help="Ignore chunks written less than this many seconds ago."),
    adapter: str = typer.Option("", "--adapter", help="Only this adapter."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Find chunks on the backends that no file references, and optionally delete them.

    Backstop for what `recover` cannot see, such as a hard kill on a backend that cannot list
    sealed chunks. Reports only, unless --delete is given.
    """
    with _handle_errors():
        orch = _make_orchestrator(store_dir, db_path)
        r = asyncio.run(orch.gc(min_age=min_age, dry_run=not delete, adapter=adapter or None))
        typer.echo(
            f"Scanned {r['scanned']} chunks: {r['referenced']} in use, {r['too_new']} too new to judge, "
            f"{r['protected']} held by running writes, {r['unreferenced']} unreferenced"
        )
        if r["skipped_adapters"]:
            typer.echo(f"Could not list: {', '.join(r['skipped_adapters'])}", err=True)
        if delete:
            typer.echo(f"Deleted {r['deleted']}" + (f", {r['failed']} failed (run again later)" if r["failed"] else ""))
        elif r["unreferenced"]:
            for c in r["candidates"][:20]:
                typer.echo(f"  {c}")
            if len(r["candidates"]) > 20:
                typer.echo(f"  ... and {len(r['candidates']) - 20} more")
            typer.echo("Nothing deleted. Run again with --delete to remove them.")


keyring_app = typer.Typer(help="Keep the data passphrase in the system keyring (Credential Manager, Keychain, Secret Service).")
app.add_typer(keyring_app, name="keyring")


@keyring_app.command("set")
def keyring_set(
    default: bool = typer.Option(False, "--default", help="Use for every store without its own entry."),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Store the passphrase so the dashboard, MCP server, WebDAV and the CLI can open the store unattended."""
    import getpass

    from picard.passphrase import KeyringUnavailable, set_passphrase

    pp = getpass.getpass("Passphrase to store: ")
    if not pp or pp != getpass.getpass("Again: "):
        typer.echo("empty or mismatched passphrase; nothing stored", err=True)
        raise typer.Exit(1)
    try:
        set_passphrase(pp, db_path, default=default)
    except KeyringUnavailable as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1)
    typer.echo("stored for every store" if default else f"stored for {db_path}")


@keyring_app.command("clear")
def keyring_clear(
    default: bool = typer.Option(False, "--default", help="Remove the default entry instead."),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Remove the stored passphrase."""
    from picard.passphrase import KeyringUnavailable, clear_passphrase

    try:
        removed = clear_passphrase(db_path, default=default)
    except KeyringUnavailable as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1)
    typer.echo("removed" if removed else "nothing was stored")
    if not removed:
        raise typer.Exit(1)


@keyring_app.command("status")
def keyring_status(
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Show where the passphrase for a store would come from (never the passphrase itself)."""
    from picard.passphrase import keyring_available, passphrase_source

    src = passphrase_source(db_path)
    typer.echo(f"store:      {db_path}")
    typer.echo(f"keyring:    {'available' if keyring_available() else 'not available'}")
    typer.echo(f"passphrase: {src or 'none found (the CLI will prompt)'}")
    if Path(db_path).exists():
        try:
            index = Index(db_path, passphrase=os.environ.get("PICARD_INDEX_PASSPHRASE") or None)
        except Exception as exc:  # an encrypted index without its passphrase, or one open elsewhere
            typer.echo(f"sealed:     unknown ({exc.__class__.__name__}: {exc})")
        else:
            sealed = index.get_master_key_record() is not None
            index.close()
            typer.echo(f"sealed:     {'yes, the passphrase is required by every entry point' if sealed else 'no'}")


@app.command(name="rotate-key")
def rotate_key_cmd(
    adapter: str = typer.Argument(..., help="Adapter name whose sealing key to rotate."),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Seal new chunks for ADAPTER under a fresh sub-key.

    Chunks already stored stay readable (each records the key version it used)
    and are not rewritten. Only affects data stored with a key ring, that is
    when a passphrase or keyfile was used to put it.
    """
    with _handle_errors():
        idx_pp = os.environ.get("PICARD_INDEX_PASSPHRASE") or None
        index = Index(db_path, passphrase=idx_pp)
        try:
            new = index.rotate_key_version(adapter)
            index.flush()
        finally:
            index.close()
        typer.echo(f"{adapter}: new chunks will use key version {new}")


@app.command(name="reseal")
def reseal_cmd(
    adapter: str = typer.Option(None, "--adapter", "-a", help="Only chunks stored on this adapter."),
    path: str = typer.Option(None, "--path", help="Only this virtual path (all its versions)."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Count what would be re-sealed."),
    keyfile: Path = typer.Option(None, "--keyfile", "-k", help="Key file instead of a passphrase."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Re-seal stored chunks under the current key after `rotate-key`.

    Needs the same passphrase or key file the data was stored with. Run it when
    nothing else is writing.
    """
    with _handle_errors():
        pp = None if keyfile else _get_passphrase(db_path)
        orch = _make_orchestrator(store_dir, db_path, keyfile=keyfile, passphrase=pp)
        report = asyncio.run(orch.reseal(adapter=adapter, path=path, dry_run=dry_run))
        verb = "would re-seal" if dry_run else "re-sealed"
        typer.echo(
            f"scanned {report['scanned']} chunks: {verb} {report['resealed']}, "
            f"already current {report['already_current']}, failed {report['failed']}"
        )
        if report["left_behind"]:
            typer.echo(
                f"{report['left_behind']} old chunks could not be deleted and are still stored "
                f"under the old key", err=True,
            )
        for line in report["errors"]:
            typer.echo(f"  error: {line}", err=True)
        if report["failed"]:
            raise typer.Exit(1)


@app.command(name="mount")
def mount_cmd(
    mountpoint: str = typer.Argument(..., help="Mount point (directory or drive letter)."),
    keyfile: Path = typer.Option(None, "--keyfile", "-k"),
    readonly: bool = typer.Option(False, "--ro", help="Mount read-only."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
) -> None:
    """Mount PICARD as a FUSE filesystem."""
    from picard.cache import BlockCache
    from picard.fuse_mount import HAS_FUSE, mount as fuse_mount

    if not HAS_FUSE:
        typer.echo(
            "FUSE not available. Install:\n"
            "  Linux: sudo apt install libfuse-dev (or equivalent)\n"
            "  macOS: brew install macfuse\n"
            "  Windows: install WinFSP from https://winfsp.dev",
            err=True,
        )
        raise typer.Exit(1)

    pp = _get_passphrase(db_path)
    orch = _make_orchestrator(store_dir, db_path, keyfile=keyfile, passphrase=pp)
    cache = BlockCache()
    typer.echo(f"Mounting PICARD at {mountpoint} ...")
    typer.echo("Press Ctrl+C to unmount.")
    fuse_mount(orch, pp, mountpoint, block_cache=cache, readonly=readonly)


@app.command(name="tor-check")
def tor_check(
    socks_port: int = typer.Option(9050, "--socks-port", help="Tor SOCKS port."),
) -> None:
    """Check if Tor is running and traffic is routed through it."""
    from picard.tor_proxy import TorProxyConfig, check_tor

    cfg = TorProxyConfig(socks_port=socks_port)

    with console.status("[bold cyan]Checking Tor connection..."):
        result = asyncio.run(check_tor(cfg))

    if result["tor"]:
        console.print(f"[bold green]✓[/] Connected to Tor")
        console.print(f"  Exit IP: {result['ip']}")
        console.print(f"  Proxy:   {result['socks_proxy']}")
    else:
        console.print(f"[bold red]✗[/] Not connected to Tor")
        if "error" in result:
            console.print(f"  Error: {result['error']}")
        console.print(f"  [dim]Make sure Tor is running on port {socks_port}[/]")


@app.command(name="tor-peer")
def tor_peer(
    onion_url: str = typer.Argument(..., help="Onion URL of the remote PICARD peer."),
    adapter_name: str = typer.Option("filesystem", "--adapter", "-a", help="Remote adapter name to use."),
    secret: str = typer.Option("", "--secret", envvar="PICARD_TRANSPORT_SECRET", help="HMAC shared secret."),
    socks_port: int = typer.Option(9050, "--socks-port", help="Local Tor SOCKS port."),
) -> None:
    """Test connectivity to a .onion PICARD peer over Tor."""
    from picard.adapters.tor import TorAdapter

    if ".onion" not in onion_url:
        console.print("[red]Error:[/] URL must be a .onion address")
        raise typer.Exit(1)

    if not onion_url.startswith("http"):
        onion_url = f"http://{onion_url}"

    adapter = TorAdapter(
        onion_url,
        adapter_name,
        secret=secret,
        socks_proxy=f"socks5://127.0.0.1:{socks_port}",
    )

    with console.status(f"[bold cyan]Connecting to peer via Tor..."):
        healthy = asyncio.run(adapter.health_check())

    if healthy:
        console.print(f"[bold green]✓[/] Peer reachable")
        console.print(f"  Onion: {onion_url}")
    else:
        console.print(f"[bold red]✗[/] Peer unreachable")
        console.print(f"  Onion: {onion_url}")
        console.print("  [dim]Check that Tor is running and the .onion service is active[/]")

    asyncio.run(adapter.close())


@app.command(name="tor-serve")
def tor_serve(
    port: int = typer.Option(8471, "--port", "-p", help="Local port to expose."),
    control_port: int = typer.Option(9051, "--control-port", help="Tor control port."),
    socks_port: int = typer.Option(9050, "--socks-port", help="Tor SOCKS port."),
    persistent: bool = typer.Option(False, "--persistent", help="Persistent .onion address across restarts."),
    existing_tor: bool = typer.Option(False, "--existing-tor", help="Use already-running Tor process."),
    secret: str = typer.Option("", "--secret", envvar="PICARD_TRANSPORT_SECRET", help="HMAC shared secret."),
    store_dir: Path = typer.Option(_DEFAULT_STORE, "--store", envvar="PICARD_STORE"),
    db_path: Path = typer.Option(_DEFAULT_DB, "--db", envvar="PICARD_DB"),
    index_passphrase: str = typer.Option("", "--index-passphrase", envvar="PICARD_INDEX_PASSPHRASE"),
) -> None:
    """Expose PICARD as a Tor hidden service (.onion).

    Starts the transport API on a local port and creates a .onion address
    that forwards to it. Other PICARD nodes connect via TorAdapter.
    """
    from picard.tor import TorConfig, TorManager
    from picard.transport import configure
    from picard.web import serve

    orch = _make_orchestrator(store_dir, db_path, index_passphrase=index_passphrase or None)
    adapter_map = {a.profile().name: a for a in orch._adapters}
    configure(adapter_map, secret)

    tor_config = TorConfig(
        socks_port=socks_port,
        control_port=control_port,
        existing_tor=existing_tor,
    )

    with console.status("[bold cyan]Starting Tor..."):
        tor = TorManager(tor_config)
        tor.start()

    with console.status("[bold cyan]Creating hidden service..."):
        if persistent:
            hs = tor.create_persistent_hidden_service(port)
        else:
            hs = tor.create_hidden_service(port)

    console.print(f"\n[bold green]✓[/] PICARD hidden service active")
    console.print(f"  Onion: http://{hs.onion_address}")
    console.print(f"  Local: http://127.0.0.1:{port}")
    console.print(f"  [dim]Press Ctrl+C to stop[/]\n")

    try:
        serve(host="127.0.0.1", port=port)
    finally:
        tor.stop()


@app.command(name="tor-mount")
def tor_mount(
    onion_url: str = typer.Argument(..., help="Onion URL of the remote PICARD peer."),
    mountpoint: str = typer.Argument(..., help="Local mount point."),
    passphrase: str = typer.Option("", "--passphrase", envvar="PICARD_PASSPHRASE"),
    adapter_name: str = typer.Option("filesystem", "--adapter", "-a", help="Remote adapter name."),
    secret: str = typer.Option("", "--secret", envvar="PICARD_TRANSPORT_SECRET"),
    socks_port: int = typer.Option(9050, "--socks-port", help="Local Tor SOCKS port."),
    readonly: bool = typer.Option(False, "--readonly", help="Mount read-only."),
) -> None:
    """Mount a remote PICARD node's filesystem over Tor via FUSE.

    Connects to a .onion PICARD peer, routes all traffic through Tor,
    and exposes the remote filesystem at the local mount point.
    """
    from picard.adapters.tor import TorAdapter
    from picard.fuse_mount import mount
    from picard.index import Index
    from picard.orchestrator import Orchestrator

    if not passphrase:
        import getpass
        passphrase = getpass.getpass("Passphrase: ")

    if not onion_url.startswith("http"):
        onion_url = f"http://{onion_url}"

    adapter = TorAdapter(
        onion_url,
        adapter_name,
        secret=secret,
        socks_proxy=f"socks5://127.0.0.1:{socks_port}",
    )

    with console.status(f"[bold cyan]Connecting to peer via Tor..."):
        healthy = asyncio.run(adapter.health_check())

    if not healthy:
        console.print(f"[bold red]✗[/] Peer unreachable: {onion_url}")
        raise typer.Exit(1)

    import shutil
    import tempfile
    tmp_dir = tempfile.mkdtemp()
    tmp_db = Path(tmp_dir) / "remote_index.db"
    idx = Index(tmp_db)
    orch = Orchestrator([adapter], idx)

    console.print(f"[bold green]✓[/] Mounting {onion_url} at {mountpoint}")
    console.print(f"  [dim]All traffic routed through Tor[/]")

    try:
        mount(orch, passphrase, mountpoint, readonly=readonly)
    finally:
        asyncio.run(adapter.close())
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass


@app.command()
def wizard(
    url: str = typer.Argument(..., help="API spec URL (OpenAPI/Swagger JSON or YAML), REST docs page, or RFC URL."),
    output_dir: Path = typer.Option(_ADAPTERS_DIR, "--output-dir", "-o", help="Directory to write the adapter."),
    filename: str = typer.Option("", "--name", "-n", help="Output filename (default: derived from _NAME)."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Validate but do not write the file."),
    info_only: bool = typer.Option(False, "--info", help="Print detected spec info and exit."),
) -> None:
    """Generate a PICARD storage adapter from an API spec or docs page.

    Accepts OpenAPI/Swagger specs (JSON or YAML), REST API documentation pages,
    or RFC URLs. For OpenAPI specs, no API key is needed. For HTML docs and RFCs,
    set ANTHROPIC_API_KEY.

    Examples:

      picard wizard https://api.example.com/openapi.json

      ANTHROPIC_API_KEY=sk-... picard wizard https://docs.example.com/api
    """
    from picard.wizard import fetch_content, wizard_info, run_wizard, detect_spec_type

    async def _run() -> None:
        with console.status(f"[bold cyan]Fetching {url}..."):
            content_type, text = await fetch_content(url)

        spec_type = detect_spec_type(url, content_type, text)
        type_label = {"openapi": "OpenAPI spec", "rfc": "RFC document", "html": "HTML docs page"}[spec_type]
        console.print(f"  [dim]Detected:[/] {type_label}")

        if info_only:
            details = wizard_info(url, content_type, text)
            table = Table(box=box.SIMPLE, show_header=False)
            table.add_column("key", style="dim")
            table.add_column("value")
            for k, v in details.items():
                table.add_row(k, str(v))
            console.print(table)
            return

        if spec_type in ("html", "rfc"):
            api_key = os.getenv("ANTHROPIC_API_KEY", "")
            if not api_key:
                console.print(
                    "[yellow]ANTHROPIC_API_KEY not set.[/] "
                    "Set it to generate adapters from HTML docs and RFCs.\n"
                    "For OpenAPI/Swagger specs, no key is required."
                )
                raise typer.Exit(1)

        label = "Validating" if dry_run else "Generating adapter"
        with console.status(f"[bold cyan]{label}..."):
            out_path, problems, _code = await run_wizard(
                url,
                output_dir=output_dir,
                filename=filename or None,
                dry_run=dry_run,
            )

        if problems:
            console.print("[bold red]Validation errors:[/]")
            for p in problems:
                console.print(f"  [red]✗[/] {p}")
            raise typer.Exit(1)

        if dry_run:
            console.print("[bold green]✓[/] Adapter validated (dry run -- file not written).")
        else:
            console.print(f"[bold green]✓[/] Adapter written: [bold]{out_path}[/]")
            console.print(f"  Review the file, then: [dim]git add {out_path} && git commit[/]")

    asyncio.run(_run())


@app.command(name="check-docs")
def check_docs(
    name: str = typer.Argument("", help="Adapter filename or name prefix to check."),
    check_all: bool = typer.Option(False, "--all", help="Check all adapters."),
    update: bool = typer.Option(False, "--update", help="Write updated _API_DOCS_HASH for changed/new adapters."),
    populate: bool = typer.Option(False, "--populate", help="Fetch and store initial hashes for adapters missing _API_DOCS_HASH."),
    concurrency: int = typer.Option(20, "--concurrency", show_default=True, help="Max concurrent HTTP requests."),
) -> None:
    """Check adapter API docs for changes since last verification.

    Fetches each adapter's _API_DOCS_URL, strips HTML noise, and compares the
    content hash to the stored _API_DOCS_HASH to detect spec changes.

    Examples:

      picard check-docs --populate          # seed hashes for all adapters

      picard check-docs --all               # report changed/unchanged/new

      picard check-docs github_commit       # check one adapter

      picard check-docs --all --update      # check and update changed hashes
    """
    from picard.adapter_docs_checker import check_adapters, populate_hashes

    adapters_dir = Path(__file__).parent / "adapters"

    if populate:
        with console.status("[bold cyan]Fetching docs and populating hashes..."):
            result = asyncio.run(populate_hashes(adapters_dir, concurrency=concurrency))
        console.print(
            f"[bold green]Done.[/] fetched={result['fetched']} "
            f"patched={result['patched']} skipped={result['skipped']} "
            f"errors={result['errors']} already_hashed={result.get('already_hashed', 0)}"
        )
        return

    names = [name] if name else None
    if not check_all and not names:
        console.print("[red]Specify an adapter name or pass --all.[/]")
        raise typer.Exit(1)

    with console.status("[bold cyan]Checking docs..."):
        results = asyncio.run(check_adapters(adapters_dir, names=names, concurrency=concurrency))

    changed = [r for r in results if r["status"] == "changed"]
    new_ = [r for r in results if r["status"] == "new"]
    errors = [r for r in results if r["status"] == "fetch_error"]
    unchanged = [r for r in results if r["status"] == "unchanged"]

    if changed:
        console.print(f"\n[bold yellow]{len(changed)} adapter(s) with CHANGED docs:[/]")
        for r in changed:
            console.print(f"  [yellow]{r['adapter']}[/]: {r['old_hash']} -> {r['new_hash']}")
            console.print(f"    [dim]{r['url']}[/]")

    if new_:
        console.print(f"\n[bold blue]{len(new_)} adapter(s) have no stored hash yet:[/]")
        for r in new_[:8]:
            console.print(f"  {r['adapter']}: [dim]{r['new_hash']}[/]")
        if len(new_) > 8:
            console.print(f"  [dim]... and {len(new_)-8} more[/]")

    if errors:
        console.print(f"\n[dim]{len(errors)} fetch error(s) (URLs unreachable or auth-gated)[/]")

    console.print(
        f"\n[bold]Summary:[/] {len(unchanged)} unchanged, "
        f"{len(changed)} changed, {len(new_)} new, {len(errors)} errors"
    )

    if update and (changed or new_):
        import re as _re
        to_update = changed + new_
        patched = 0
        for r in to_update:
            if not r["new_hash"]:
                continue
            p = adapters_dir / r["adapter"]
            try:
                src = p.read_text(encoding="utf-8", errors="ignore")
                new_hash_line = f'_API_DOCS_HASH = "{r["new_hash"]}"'
                if "_API_DOCS_HASH" in src:
                    src = _re.sub(r'_API_DOCS_HASH\s*=\s*"[^"]*"', new_hash_line, src)
                else:
                    src = _re.sub(
                        r'(_LAST_VERIFIED\s*=\s*"[^"]*")',
                        r"\1\n" + new_hash_line,
                        src,
                    )
                p.write_text(src, encoding="utf-8")
                patched += 1
            except Exception:
                pass
        console.print(f"[bold green]Updated {patched} file(s).[/]")

    if changed:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
