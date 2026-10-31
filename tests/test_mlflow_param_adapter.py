"""Tests for mlflow_param_adapter."""
import os
import tempfile
import asyncio
import pytest

from picard.adapters.mlflow_param_adapter import MlflowParamAdapter

CHUNK = "PCHK:2:testmanifest001:0:0:1:aGVsbG93b3JsZA=="


@pytest.fixture
def adapter(tmp_path):
    mlflow = pytest.importorskip("mlflow")
    tracking_uri = str(tmp_path / "mlruns")
    return MlflowParamAdapter(tracking_uri=tracking_uri, experiment_name="picard-test")


def test_roundtrip(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        result = await adapter.read_chunk(ref)
        assert result == CHUNK

    asyncio.run(run())


def test_list_chunks(adapter):
    async def run():
        ref1 = await adapter.write_chunk(CHUNK)
        ref2 = await adapter.write_chunk(CHUNK)
        refs = await adapter.list_chunks("testmanifest001")
        assert len(refs) >= 2

    asyncio.run(run())


def test_delete_chunk(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        ok = await adapter.delete_chunk(ref)
        assert ok

    asyncio.run(run())


def test_health_check(adapter):
    async def run():
        return await adapter.health_check()

    assert asyncio.run(run())
