"""One way to build the storage stack for every entry point.

The dashboard, the MCP server, WebDAV and the CLI each wired up their own index, adapters and
orchestrator, and they had drifted apart: MCP read its adapters from ``picard.toml`` (the file for
Tor, LLM and credentials) instead of ``config.toml`` and so never saw the adapters configured in the
dashboard; the CLI and MCP ignored ``index_db`` from the config; the dashboard dropped the erasure
parameters of a RAID pool; none of the unattended ones could open a sealed store. This module is
the single place that decides all of it.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from picard.adapters.base import Adapter
from picard.config import (
    DEFAULT_CONFIG_PATH,
    PicardConfig,
    default_index_path,
    default_store_dir,
    load_config,
    orchestrator_options,
    resolve_params,
)
from picard.index import Index
from picard.journal import Journal
from picard.keys import KeyRing, ring_for_store
from picard.orchestrator import Orchestrator


def _warn_stderr(message: str) -> None:
    print(f"warning: {message}", file=sys.stderr)


def build_adapters(
    cfg: PicardConfig,
    store_dir: Path | None = None,
    *,
    warn: Callable[[str], None] | None = None,
) -> list[Adapter]:
    """Adapters from the config, with ``[raid]`` pools replacing their members.

    An adapter that fails to load is reported through *warn* and skipped. With none left, the
    default filesystem store is used.
    """
    from picard.adapters.filesystem import FilesystemAdapter
    from picard.raid import RaidLevel, RaidPool
    from picard.registry import instantiate

    warn = warn or _warn_stderr
    by_name: dict[str, Adapter] = {}
    adapters: list[Adapter] = []
    for entry in cfg.adapters:
        if not entry.enabled:
            continue
        try:
            adapter = instantiate(entry.type, **resolve_params(entry.params))
        except Exception as exc:
            warn(f"adapter {entry.name!r} ({entry.type}) failed to load: {exc}")
            continue
        adapters.append(adapter)
        by_name[entry.name] = adapter

    if cfg.raid:
        pooled: set[str] = set()
        pools: list[Adapter] = []
        for raid_entry in cfg.raid:
            members = [by_name[n] for n in raid_entry.adapters if n in by_name]
            if len(members) < 2:
                continue
            pools.append(RaidPool(
                members,
                RaidLevel(raid_entry.level),
                mirror_count=raid_entry.mirror_count,
                erasure_k=raid_entry.erasure_k,
                erasure_m=raid_entry.erasure_m,
            ))
            pooled.update(raid_entry.adapters)
        adapters = pools + [a for n, a in by_name.items() if n not in pooled]

    if not adapters:
        store = Path(store_dir) if store_dir else default_store_dir()
        store.mkdir(parents=True, exist_ok=True)
        adapters = [FilesystemAdapter(store)]
    return adapters


@dataclass
class Runtime:
    index: Index
    orchestrator: Orchestrator
    key_ring: KeyRing | None
    passphrase: str | None
    index_path: Path

    def close(self) -> None:
        try:
            self.index.flush()
        finally:
            self.index.close()


def build_runtime(
    *,
    config_path: Path | None = None,
    db_path: str | Path | None = None,
    store_dir: Path | None = None,
    index_passphrase: str | None = None,
    passphrase: str | None = None,
    keyfile: Path | None = None,
    warn: Callable[[str], None] | None = None,
) -> Runtime:
    """Index, adapters, key ring and orchestrator for an unattended entry point.

    Raises :class:`picard.keys.SealedStoreError` when the store is sealed and no passphrase is
    available (environment variable or system keyring).
    """
    try:
        cfg = load_config(config_path or DEFAULT_CONFIG_PATH)
    except Exception as exc:
        (warn or _warn_stderr)(f"could not read the config ({exc}); using defaults")
        cfg = PicardConfig()

    path = Path(db_path).expanduser() if db_path else default_index_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    import os
    idx_pp = index_passphrase or os.environ.get("PICARD_INDEX_PASSPHRASE") or None
    index = Index(path, passphrase=idx_pp)
    try:
        ring, pp = ring_for_store(index, path, passphrase=passphrase, keyfile=keyfile)
        adapters = build_adapters(cfg, store_dir, warn=warn)
        journal = Journal(index.connection, write_lock=index.write_lock)
        orch = Orchestrator(
            adapters, index, key_ring=ring, journal=journal, **orchestrator_options(cfg),
        )
    except BaseException:
        index.close()
        raise
    return Runtime(index=index, orchestrator=orch, key_ring=ring, passphrase=pp, index_path=path)
