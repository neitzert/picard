"""Tests for unity_playerprefs_adapter (credential-free, pure file I/O)."""

import pytest
import tempfile
import os
from pathlib import Path

from picard.adapters.unity_playerprefs_adapter import UnityPlayerPrefsAdapter


@pytest.fixture
def adapter(tmp_path):
    prefs_file = tmp_path / "prefs"
    return UnityPlayerPrefsAdapter(prefs_file=str(prefs_file))


CHUNK = "PCHK:2:test-manifest-unity:0:1:1:dGVzdC1kYXRh"


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    await adapter.write_chunk(CHUNK)
    await adapter.write_chunk(CHUNK)
    refs = await adapter.list_chunks("test-manifest-unity")
    assert len(refs) >= 2


@pytest.mark.asyncio
async def test_delete(adapter):
    ref = await adapter.write_chunk(CHUNK)
    deleted = await adapter.delete_chunk(ref)
    assert deleted
    adapter._reg.clear()
    result = await adapter.read_chunk(ref)
    assert result == ""


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert result is True


@pytest.mark.asyncio
async def test_persists_across_instances(tmp_path):
    prefs = tmp_path / "prefs"
    a1 = UnityPlayerPrefsAdapter(prefs_file=str(prefs))
    ref = await a1.write_chunk(CHUNK)
    await a1.close()

    a2 = UnityPlayerPrefsAdapter(prefs_file=str(prefs))
    result = await a2.read_chunk(ref)
    assert result == CHUNK
