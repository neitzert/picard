"""Tests for the Sentry breadcrumb adapter -- mocked, no sentry-sdk calls."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.sentry_breadcrumb_adapter import SentryBreadcrumbAdapter
from picard.chunker import Chunk


def _enc(manifest_id: str = "m1") -> str:
    return Chunk(version=1, manifest_id=manifest_id, block_index=0,
                 chunk_index=0, total_chunks=1, payload=b"snt").encode()


def _make(**kw) -> SentryBreadcrumbAdapter:
    defaults = dict(dsn="https://key@sentry.io/123")
    defaults.update(kw)
    return SentryBreadcrumbAdapter(**defaults)


class TestProfile:
    def test_name(self):
        assert _make().profile().name == "sentry-breadcrumb"
        assert _make().profile().persistent is True


@pytest.mark.asyncio
class TestSentryBreadcrumbAdapter:
    async def test_write_chunk(self):
        a = _make()
        enc = _enc()
        with patch("sentry_sdk.push_scope") as mock_scope, \
             patch("sentry_sdk.capture_message", return_value="evt1"):
            mock_scope.return_value.__enter__ = MagicMock(return_value=MagicMock())
            mock_scope.return_value.__exit__ = MagicMock(return_value=False)
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "sentry-breadcrumb"
        loc = json.loads(ref.location)
        assert loc["manifest"] == "m1"
        assert loc["event_id"] == "evt1"

    async def test_read_from_cache(self):
        a = _make()
        enc = _enc()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="sentry-breadcrumb",
            location=json.dumps({"token": "tok1", "event_id": "evt1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_missing_raises(self):
        a = _make()
        ref = StoredChunkRef(
            adapter_name="sentry-breadcrumb",
            location=json.dumps({"token": "missing", "event_id": "", "manifest": "m1"}),
        )
        with pytest.raises(KeyError):
            await a.read_chunk(ref)

    async def test_delete_chunk(self):
        a = _make()
        a._reg["t1"] = "x"
        ref = StoredChunkRef(
            adapter_name="sentry-breadcrumb",
            location=json.dumps({"token": "t1", "event_id": "", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_list_chunks(self):
        a = _make()
        enc = _enc()
        a._reg["tok1"] = enc
        refs = await a.list_chunks("m1")
        assert any(json.loads(r.location)["token"] == "tok1" for r in refs)

    async def test_health_check_no_dsn(self):
        a = SentryBreadcrumbAdapter(dsn="")
        assert await a.health_check() is False

    async def test_health_check_with_dsn(self):
        with patch("sentry_sdk.init"):
            a = _make()
            assert await a.health_check() is True

    async def test_close(self):
        a = _make()
        a._reg["k"] = "v"
        a._event_ids["k"] = "e1"
        await a.close()
        assert a._reg == {}
        assert a._event_ids == {}
