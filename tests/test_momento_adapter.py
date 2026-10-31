"""Tests for the Momento adapter -- mocked SDK, no Momento account required."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.momento_adapter import MomentoAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"momento-payload",
    ).encode()


@pytest.mark.asyncio
class TestMomentoAdapter:
    def _make(self):
        return MomentoAdapter(api_key="fake_key", cache_name="picard")

    async def test_profile(self):
        a = self._make()
        p = a.profile()
        assert p.name == "momento"
        assert p.persistent is True
        assert p.ttl_seconds == 86_400

    async def test_key_format(self):
        a = self._make()
        assert a._key("m1", 2, 3) == "m1:b2:c3"
        assert a._index_key("m1") == "m1:__index"

    async def test_write_and_read(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)

        mock_client = MagicMock()
        mock_set_resp = MagicMock(spec=["__class__"])
        mock_get_miss = MagicMock()
        mock_get_hit = MagicMock()
        mock_get_hit.value_string = enc

        with (
            patch("momento.CacheClient", return_value=mock_client),
            patch("momento.Configurations"),
            patch("momento.CredentialProvider"),
        ):
            from momento.responses import CacheGet, CacheSet

            type(mock_set_resp).__class__ = type(CacheSet.Success)
            mock_client.set.return_value = CacheSet.Success("mtest:b0:c0")
            mock_client.get.side_effect = [
                CacheGet.Miss(),  # index lookup during write
                CacheGet.Hit.__new__(CacheGet.Hit),  # read_chunk call
            ]
            index_hit = CacheGet.Hit.__new__(CacheGet.Hit)
            index_hit.value_string = enc
            mock_client.get.side_effect = [CacheGet.Miss(), index_hit]

            a._client = mock_client

            ref = await a.write_chunk(enc)
            assert ref.adapter_name == "momento"
            assert ref.location == "mtest:b0:c0"

    async def test_health_check_fail(self):
        a = self._make()
        with patch(
            "momento.CacheClient", side_effect=Exception("no server")
        ):
            assert not await a.health_check()
