"""Tests for dvc_artifact_adapter."""
import asyncio
import pytest

from picard.adapters.dvc_artifact_adapter import DvcArtifactAdapter

yaml = pytest.importorskip("yaml")

CHUNK = "PCHK:2:dvcmanifest001:0:0:1:aGVsbG93b3JsZA=="


@pytest.fixture
def adapter(tmp_path):
    return DvcArtifactAdapter(repo_path=str(tmp_path))


def test_roundtrip(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        result = await adapter.read_chunk(ref)
        assert result == CHUNK

    asyncio.run(run())


def test_list_chunks(adapter):
    async def run():
        await adapter.write_chunk(CHUNK)
        await adapter.write_chunk(CHUNK)
        refs = await adapter.list_chunks("dvcmanifest001")
        assert len(refs) == 2

    asyncio.run(run())


def test_delete_chunk(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        ok = await adapter.delete_chunk(ref)
        assert ok
        refs = await adapter.list_chunks("dvcmanifest001")
        assert len(refs) == 0

    asyncio.run(run())


def test_health_check(adapter):
    async def run():
        return await adapter.health_check()

    assert asyncio.run(run())
