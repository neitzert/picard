"""Tests for the Nostr addressable event adapter -- mocked."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.nostr_addressable_event_adapter import (
    NostrAddressableEventAdapter,
    _extract_manifest,
)
from picard.chunker import Chunk

_PRIVKEY = "0" * 63 + "1"


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"payload",
    ).encode()


def _make_adapter(**kwargs) -> NostrAddressableEventAdapter:
    defaults = dict(relay_url="ws://relay.test", privkey_hex=_PRIVKEY)
    defaults.update(kwargs)
    return NostrAddressableEventAdapter(**defaults)


class TestProfile:
    def test_name(self):
        a = _make_adapter()
        p = a.profile()
        assert p.name == "nostr-addressable-event"
        assert p.persistent is True


@pytest.mark.asyncio
class TestNostrAddressableEventAdapter:
    async def test_write_uses_kind_30001(self):
        a = _make_adapter()
        enc = _sample_encoded()
        sent_events = []

        async def fake_publish(ev):
            sent_events.append(ev)

        a._publish_event = fake_publish
        a._session = AsyncMock()
        ref = await a.write_chunk(enc)

        assert len(sent_events) == 1
        assert sent_events[0]["kind"] == 30001
        d_tags = [t for t in sent_events[0]["tags"] if t[0] == "d"]
        assert len(d_tags) == 1
        assert ref.adapter_name == "nostr-addressable-event"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        tok = "mytoken"
        a._reg[tok] = enc
        ref = StoredChunkRef(
            adapter_name="nostr-addressable-event",
            location=json.dumps({"token": tok, "event_id": "x",
                                  "pubkey": "pub", "manifest": "m1"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_sends_kind5(self):
        a = _make_adapter()
        tok = "tok1"
        a._reg[tok] = "enc"
        sent_events = []

        async def fake_publish(ev):
            sent_events.append(ev)

        a._publish_event = fake_publish
        ref = StoredChunkRef(
            adapter_name="nostr-addressable-event",
            location=json.dumps({"token": tok, "event_id": "e" * 64,
                                  "pubkey": "p" * 64, "manifest": "m1"}),
        )
        result = await a.delete_chunk(ref)
        assert result is True
        assert tok not in a._reg
        assert sent_events[0]["kind"] == 5

    async def test_list_from_cache(self):
        a = _make_adapter()
        a._reg["tok1"] = _sample_encoded("m1")
        a._reg["tok2"] = _sample_encoded("m1")
        refs = await a.list_chunks("m1")
        assert len(refs) == 2

    async def test_health_check_no_credentials(self):
        a = NostrAddressableEventAdapter()
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
