"""Tests for the Discord presence adapter -- mocked IPC, no real Discord needed."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.discord_presence_adapter import DiscordPresenceAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"presence",
    ).encode()


def _make_adapter(**kwargs) -> DiscordPresenceAdapter:
    defaults = dict(client_id="1000000000000000000")
    defaults.update(kwargs)
    return DiscordPresenceAdapter(**defaults)


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "discord-presence"
        assert p.persistent is False
        assert p.max_chunk_bytes == 128


@pytest.mark.asyncio
class TestDiscordPresenceAdapter:
    async def test_write_stores_in_reg(self):
        a = _make_adapter()
        enc = _sample_encoded()
        with patch.object(a, "_set_activity"):
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "discord-presence"
        loc = json.loads(ref.location)
        assert loc["manifest"] == "m1"
        assert a._reg[loc["token"]] == enc

    async def test_read_from_reg(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="discord-presence",
            location=json.dumps({"token": "tok1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_missing_returns_empty(self):
        a = _make_adapter()
        ref = StoredChunkRef(
            adapter_name="discord-presence",
            location=json.dumps({"token": "nope", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == ""

    async def test_delete_removes_from_reg(self):
        a = _make_adapter()
        a._reg["tok1"] = "enc"
        a._current_token = "tok1"
        ref = StoredChunkRef(
            adapter_name="discord-presence",
            location=json.dumps({"token": "tok1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "tok1" not in a._reg
        assert a._current_token is None

    async def test_list_chunks_filters_manifest(self):
        a = _make_adapter()
        a._reg["t1"] = _sample_encoded("m1")
        a._reg["t2"] = _sample_encoded("m2")
        refs = await a.list_chunks("m1")
        assert len(refs) == 1
        assert json.loads(refs[0].location)["token"] == "t1"

    async def test_health_check_ipc_not_running(self):
        a = _make_adapter()
        with patch.object(a, "_open_ipc", side_effect=RuntimeError("no ipc")):
            result = await a.health_check()
        assert result is False

    async def test_close_clears_reg(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        a._current_token = "k"
        await a.close()
        assert a._reg == {}
        assert a._current_token is None
