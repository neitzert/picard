"""The encrypted index: cheap to write after every change, and its journal survives a kill.

Each write used to run Argon2id (~100 ms). The key is now derived once and reused. And the
journal lived only in memory until the index was flushed, so a hard kill mid-put lost the
record of which chunks to clean up; a put now checkpoints it.
"""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import textwrap
import threading
from pathlib import Path

import pytest

from picard import crypto
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.crypto import encrypt
from picard.index import Index
from picard.journal import Journal
from picard.manifest import Manifest
from picard.orchestrator import Orchestrator

PP = "pw"
IPP = "index-pass"


@pytest.fixture
def argon_calls(monkeypatch):
    calls = {"n": 0}
    real = crypto.hash_secret_raw

    def counting(*a, **kw):
        calls["n"] += 1
        return real(*a, **kw)

    monkeypatch.setattr(crypto, "hash_secret_raw", counting)
    return calls


def add(idx, i):
    idx.save_manifest(Manifest(path=f"/f{i}", parent_path="/"))


class TestFormat:
    def test_new_files_use_the_reusable_key_format(self, tmp_path):
        db = tmp_path / "i.db"
        add(Index(db, passphrase=IPP), 1)
        assert db.read_bytes()[:5] == b"PCIX\x02"

    def test_roundtrip_and_wrong_passphrase(self, tmp_path):
        db = tmp_path / "i.db"
        idx = Index(db, passphrase=IPP)
        for i in range(5):
            add(idx, i)
        assert Index(db, passphrase=IPP).list_paths() == [f"/f{i}" for i in range(5)]
        with pytest.raises(Exception):
            Index(db, passphrase="wrong")

    def test_old_files_still_open_and_are_upgraded_on_the_next_write(self, tmp_path):
        db = tmp_path / "i.db"
        idx = Index(":memory:")
        add(idx, 1)
        sql = "\n".join(idx.connection.iterdump()) + "\n"
        db.write_bytes(b"PCIX\x01" + encrypt(sql.encode(), IPP))  # what older versions wrote
        old = Index(db, passphrase=IPP)
        assert old.list_paths() == ["/f1"]
        add(old, 2)
        assert db.read_bytes()[:5] == b"PCIX\x02"
        assert Index(db, passphrase=IPP).list_paths() == ["/f1", "/f2"]

    def test_plaintext_sqlite_with_a_passphrase_is_still_migrated(self, tmp_path):
        db = tmp_path / "i.db"
        plain = Index(db)
        add(plain, 1)
        plain.close()
        enc = Index(db, passphrase=IPP)
        add(enc, 2)
        assert db.read_bytes()[:5] == b"PCIX\x02"
        assert Index(db, passphrase=IPP).list_paths() == ["/f1", "/f2"]

    def test_persists_on_flush(self, tmp_path):
        assert Index(":memory:").persists_on_flush is False
        assert Index(tmp_path / "plain.db").persists_on_flush is False
        assert Index(tmp_path / "enc.db", passphrase=IPP).persists_on_flush is True


class TestKeyReuse:
    def test_one_derivation_for_many_writes(self, tmp_path, argon_calls):
        idx = Index(tmp_path / "i.db", passphrase=IPP)
        for i in range(25):
            add(idx, i)
        assert argon_calls["n"] == 1

    def test_reopening_derives_once_and_writes_reuse_it(self, tmp_path, argon_calls):
        db = tmp_path / "i.db"
        add(Index(db, passphrase=IPP), 0)
        argon_calls["n"] = 0
        idx = Index(db, passphrase=IPP)
        assert argon_calls["n"] == 1
        for i in range(1, 10):
            add(idx, i)
        assert argon_calls["n"] == 1

    def test_the_key_is_retired_after_many_flushes(self, tmp_path, argon_calls, monkeypatch):
        monkeypatch.setattr("picard.index._MAX_FLUSHES_PER_KEY", 3)
        idx = Index(tmp_path / "i.db", passphrase=IPP)
        for i in range(7):
            add(idx, i)
        assert argon_calls["n"] == 3  # writes 1-3, 4-6, 7
        assert len(Index(tmp_path / "i.db", passphrase=IPP).list_paths()) == 7

    def test_every_file_has_its_own_nonce(self, tmp_path):
        db = tmp_path / "i.db"
        idx = Index(db, passphrase=IPP)
        seen = set()
        for i in range(10):
            add(idx, i)
            seen.add(db.read_bytes()[5 + 18:5 + 30])
        assert len(seen) == 10

    def test_concurrent_writers_never_lose_the_newest_state(self, tmp_path):
        db = tmp_path / "i.db"
        idx = Index(db, passphrase=IPP)
        errors = []

        def work(base):
            try:
                for i in range(15):
                    add(idx, base * 100 + i)
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        threads = [threading.Thread(target=work, args=(t,)) for t in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert errors == []
        assert len(Index(db, passphrase=IPP).list_paths()) == 90


class MemAdapter(Adapter):
    def __init__(self):
        self.store: dict[str, str] = {}
        self._n = 0

    def profile(self):
        return AdapterProfile(name="mem", max_chunk_bytes=4096, persistent=True,
                              ordered=False, rate_limit_per_min=10**6)

    async def write_chunk(self, s):
        self._n += 1
        loc = f"mem://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name="mem", location=loc)

    async def read_chunk(self, ref):
        return self.store[ref.location]

    async def delete_chunk(self, ref):
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, mid):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


def counted_orchestrator(index, journal=True):
    j = Journal(index.connection, write_lock=index.write_lock) if journal else None
    calls = {"n": 0}
    real = index.flush

    def counting():
        calls["n"] += 1
        return real()

    index.flush = counting
    return Orchestrator([MemAdapter()], index, block_size=1024, journal=j), calls


@pytest.mark.asyncio
class TestCheckpointing:
    async def test_begin_and_commit_always_flush(self, tmp_path, monkeypatch):
        monkeypatch.setattr("picard.orchestrator._JOURNAL_FLUSH_INTERVAL", 10_000)
        orch, calls = counted_orchestrator(Index(tmp_path / "i.db", passphrase=IPP))
        await orch.put("/f", os.urandom(6000), PP)  # six chunks
        assert calls["n"] == 2  # one when the put starts, one when it commits

    async def test_interval_zero_flushes_after_every_chunk(self, tmp_path, monkeypatch):
        monkeypatch.setattr("picard.orchestrator._JOURNAL_FLUSH_INTERVAL", 0)
        orch, calls = counted_orchestrator(Index(tmp_path / "i.db", passphrase=IPP))
        await orch.put("/f", os.urandom(6000), PP)
        assert calls["n"] >= 2 + 6

    async def test_a_plain_index_is_never_flushed_by_the_checkpoint(self, tmp_path, monkeypatch):
        monkeypatch.setattr("picard.orchestrator._JOURNAL_FLUSH_INTERVAL", 0)
        orch, calls = counted_orchestrator(Index(tmp_path / "plain.db"))
        await orch.put("/f", os.urandom(6000), PP)
        assert calls["n"] == 1  # only the commit, which is a no-op for a plain index

    async def test_no_journal_means_no_checkpoints(self, tmp_path, monkeypatch):
        monkeypatch.setattr("picard.orchestrator._JOURNAL_FLUSH_INTERVAL", 0)
        orch, calls = counted_orchestrator(Index(tmp_path / "i.db", passphrase=IPP), journal=False)
        await orch.put("/f", os.urandom(6000), PP)
        assert calls["n"] == 0 or calls["n"] == 1  # save_manifest's own autoflush at most

    async def test_checkpoint_runs_off_the_event_loop(self, tmp_path, monkeypatch):
        monkeypatch.setattr("picard.orchestrator._JOURNAL_FLUSH_INTERVAL", 0)
        threads = set()
        idx = Index(tmp_path / "i.db", passphrase=IPP)
        real = idx.flush

        def spy():
            threads.add(threading.current_thread())
            return real()

        idx.flush = spy
        j = Journal(idx.connection, write_lock=idx.write_lock)
        orch = Orchestrator([MemAdapter()], idx, block_size=1024, journal=j)
        await orch.put("/f", os.urandom(4000), PP)
        main = threading.current_thread()
        assert threads and any(t is not main for t in threads)

    async def test_put_still_roundtrips(self, tmp_path):
        idx = Index(tmp_path / "i.db", passphrase=IPP)
        orch, _ = counted_orchestrator(idx)
        data = os.urandom(5000)
        await orch.put("/f", data, PP)
        assert await orch.get("/f", PP) == data


KILL_SCRIPT = textwrap.dedent('''
    import asyncio, os, sys
    from pathlib import Path
    import picard.orchestrator as orch_mod
    from picard.adapters.filesystem import FilesystemAdapter
    from picard.index import Index
    from picard.journal import Journal
    from picard.orchestrator import Orchestrator

    root, interval, can_list, kill_at = Path(sys.argv[1]), float(sys.argv[2]), sys.argv[3] == "1", int(sys.argv[4])
    orch_mod._JOURNAL_FLUSH_INTERVAL = interval

    class Dying(FilesystemAdapter):
        n = 0
        async def write_chunk(self, s):
            ref = await super().write_chunk(s)
            Dying.n += 1
            if Dying.n == kill_at:
                os._exit(1)
            return ref
        async def list_chunks(self, manifest_id):
            return await super().list_chunks(manifest_id) if can_list else []

    async def main():
        idx = Index(root / "index.db", passphrase="index-pass")
        orch = Orchestrator([Dying(root / "chunks")], idx, block_size=1024,
                            journal=Journal(idx.connection, write_lock=idx.write_lock))
        await orch.put("/big", os.urandom(20000), "pw")

    asyncio.run(main())
''')


def chunk_files(root):
    return [p for p in (root / "chunks").rglob("*") if p.is_file()]


def kill_put(tmp_path, interval, can_list, kill_at):
    script = tmp_path / "kill.py"
    script.write_text(KILL_SCRIPT, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(script), str(tmp_path), str(interval), "1" if can_list else "0", str(kill_at)],
        capture_output=True, text=True, timeout=180,
    )
    assert proc.returncode == 1, proc.stderr[-400:]


async def recover(tmp_path, can_list):
    from picard.adapters.filesystem import FilesystemAdapter

    class Fs(FilesystemAdapter):
        async def list_chunks(self, manifest_id):
            return await super().list_chunks(manifest_id) if can_list else []

    idx = Index(tmp_path / "index.db", passphrase=IPP)
    orch = Orchestrator([Fs(tmp_path / "chunks")], idx, block_size=1024,
                        journal=Journal(idx.connection, write_lock=idx.write_lock))
    return await orch.recover()


@pytest.mark.asyncio
class TestHardKillWithAnEncryptedIndex:
    async def test_journal_records_survive_when_checkpointed(self, tmp_path):
        kill_put(tmp_path, interval=0, can_list=False, kill_at=5)
        assert len(chunk_files(tmp_path)) == 5
        result = await recover(tmp_path, can_list=False)
        # four chunks were logged and checkpointed; the fifth died before it was logged
        assert result["recovered"] == 1 and result["cleaned_chunks"] == 4
        assert len(chunk_files(tmp_path)) == 1

    async def test_listing_catches_the_unlogged_chunk_too(self, tmp_path):
        kill_put(tmp_path, interval=0, can_list=True, kill_at=5)
        result = await recover(tmp_path, can_list=True)
        assert result["recovered"] == 1 and chunk_files(tmp_path) == []

    async def test_the_entry_exists_even_with_the_default_interval(self, tmp_path):
        # killed within the first second: no periodic checkpoint ran, but the forced
        # one at the start of the put recorded the manifest id, so listing finds everything
        kill_put(tmp_path, interval=3600, can_list=True, kill_at=6)
        assert len(chunk_files(tmp_path)) == 6
        result = await recover(tmp_path, can_list=True)
        assert result["recovered"] == 1 and chunk_files(tmp_path) == []

    async def test_without_a_checkpoint_or_listing_the_chunk_log_still_finds_them(self, tmp_path):
        # no listing and no periodic checkpoint: the index never saw the chunks, but each was
        # appended to the encrypted chunk log next to it. (This used to leave them behind.)
        kill_put(tmp_path, interval=3600, can_list=False, kill_at=4)
        result = await recover(tmp_path, can_list=False)
        assert result["recovered"] == 1
        # the 4th landed an instant before the kill, before it could be logged
        assert result["cleaned_chunks"] == 3
        assert len(chunk_files(tmp_path)) == 1
