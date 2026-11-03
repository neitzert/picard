"""What users see when a delete leaves chunks queued, and `recover --force`."""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys

import httpx
import pytest
from typer.testing import CliRunner

from picard import cli, web
from picard.adapters.filesystem import FilesystemAdapter
from picard.index import Index

PP = "pw"


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    for var in ("PICARD_RM_MODE", "PICARD_BLOCK_KDF", "PICARD_DB", "PICARD_STORE", "PICARD_INDEX_PASSPHRASE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("PICARD_PASSPHRASE", PP)
    monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")


def run(*args):
    return CliRunner().invoke(cli.app, list(args))


def store_flags(tmp_path):
    return ["--store", str(tmp_path / "chunks"), "--db", str(tmp_path / "idx.db")]


def put(tmp_path, path="/doc", data=None):
    orch = cli._make_orchestrator(tmp_path / "chunks", tmp_path / "idx.db", passphrase=PP)
    asyncio.run(orch.put(path, data or os.urandom(3000), PP))
    orch._index.close()


class TestCli:
    def test_rm_warns_when_a_backend_leaves_chunks_behind_then_recover_finishes(self, tmp_path, monkeypatch):
        put(tmp_path)

        async def refuse(self, ref):
            raise OSError("disk went away")

        real = FilesystemAdapter.delete_chunk
        monkeypatch.setattr(FilesystemAdapter, "delete_chunk", refuse)
        r = run("rm", "/doc", *store_flags(tmp_path))
        assert r.exit_code == 0 and "removed /doc" in r.output
        assert "queued" in r.output and "picard recover" in r.output
        assert [p for p in (tmp_path / "chunks").rglob("*.pchk")], "the chunks are still on disk"

        monkeypatch.setattr(FilesystemAdapter, "delete_chunk", real)
        r = run("recover", *store_flags(tmp_path))
        assert r.exit_code == 0 and "Cleaned" in r.output
        assert not list((tmp_path / "chunks").rglob("*.pchk"))
        assert "queued" not in run("rm", "/nothing", *store_flags(tmp_path)).output

    def test_purge_warns_too(self, tmp_path, monkeypatch):
        put(tmp_path)

        async def refuse(self, ref):
            raise OSError("nope")

        monkeypatch.setattr(FilesystemAdapter, "delete_chunk", refuse)
        r = run("purge", "/doc", *store_flags(tmp_path))
        assert r.exit_code == 0 and "purged /doc" in r.output and "queued" in r.output

    def test_recover_skips_a_live_foreign_write_unless_forced(self, tmp_path):
        put(tmp_path)
        idx = Index(tmp_path / "idx.db")
        from picard.journal import Journal
        j = Journal(idx.connection, write_lock=idx.write_lock)
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            jid = j.begin("put", "/inflight", "m-other-process")
            idx.connection.execute("UPDATE journal_entries SET owner_pid=? WHERE journal_id=?", (sleeper.pid, jid))
            idx.connection.commit()
            idx.close()
            r = run("recover", *store_flags(tmp_path))
            assert "Skipped 1 still running" in r.output and "Recovered 0" in r.output
            r = run("recover", "--force", *store_flags(tmp_path))
            assert "Recovered 1" in r.output and "Skipped" not in r.output
        finally:
            sleeper.kill()
            sleeper.wait()

    def test_keyring_status_on_an_encrypted_index(self, tmp_path, monkeypatch):
        monkeypatch.setenv("PICARD_INDEX_PASSPHRASE", "ipp")
        put(tmp_path)
        r = run("keyring", "status", "--db", str(tmp_path / "idx.db"))
        assert r.exit_code == 0 and "sealed:     yes" in r.output
        monkeypatch.delenv("PICARD_INDEX_PASSPHRASE")
        r = run("keyring", "status", "--db", str(tmp_path / "idx.db"))
        assert r.exit_code == 0 and "sealed:     unknown" in r.output


class TestDashboard:
    def api(self):
        transport = httpx.ASGITransport(app=web.app, client=("127.0.0.1", 40020))
        return httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8471",
            headers={"X-Picard-Token": web._AUTH_TOKEN, "Origin": "http://127.0.0.1:8471"},
        )

    @pytest.mark.asyncio
    async def test_delete_and_purge_report_queued_chunks(self, tmp_path, monkeypatch):
        orch = cli._make_orchestrator(tmp_path / "chunks", tmp_path / "idx.db", passphrase=PP)
        monkeypatch.setattr(web, "_orch", orch)
        await orch.put("/a", os.urandom(2500), PP)
        await orch.put("/b", os.urandom(2500), PP)

        async def refuse(self, ref):
            raise OSError("down")

        real = FilesystemAdapter.delete_chunk
        monkeypatch.setattr(FilesystemAdapter, "delete_chunk", refuse)
        async with self.api() as c:
            r = await c.delete("/api/fs/rm", params={"path": "/a"})
            assert r.status_code == 200 and r.json()["pending_deletes"] >= 1
            r = await c.delete("/api/fs/purge", params={"path": "/b"})
            assert r.status_code == 200 and r.json()["pending_deletes"] >= 2
            monkeypatch.setattr(FilesystemAdapter, "delete_chunk", real)
            r = await c.post("/api/recover")
            body = r.json()
            assert r.status_code == 200 and body["failed_chunks"] == 0 and body["cleaned_chunks"] >= 2
            assert body["skipped_in_flight"] == 0
        assert orch.pending_deletes() == 0
        orch._index.close()

    def test_the_ui_surfaces_the_queue(self):
        html = (web.Path(web.__file__).parent / "ui.html").read_text(encoding="utf-8")
        assert "pending_deletes" in html and "queued for retry" in html
