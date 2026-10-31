"""Tests for the Nostr replaceable event adapter -- mocked websocket."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.nostr_replaceable_event_adapter import (
    NostrReplaceableEventAdapter,
    _extract_manifest,
    _pubkey_from_privkey,
)
from picard.chunker import Chunk

_PRIVKEY = "0" * 63 + "1"


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"hi",
    ).encode()


def _make_adapter(**kwargs) -> NostrReplaceableEventAdapter:
    defaults = dict(relay_url="ws://relay.test", privkey_hex=_PRIVKEY)
    defaults.update(kwargs)
    return NostrReplaceableEventAdapter(**defaults)


class TestExtractManifest:
    def test_valid(self):
        enc = _sample_encoded("abc")
        assert _extract_manifest(enc) == "abc"

    def test_invalid(self):
        assert _extract_manifest("garbage") == ""


class TestProfile:
    def test_name(self):
        a = _make_adapter()
        p = a.profile()
        assert p.name == "nostr-replaceable-event"
        assert p.persistent is True
        assert p.max_chunk_bytes >= 1024


@pytest.mark.asyncio
class TestNostrReplaceableEventAdapter:
    async def test_write_stores_in_reg(self):
        a = _make_adapter()
        enc = _sample_encoded()

        async def fake_publish(ev):
            pass

        a._publish_event = fake_publish
        a._session = AsyncMock()
        ref = await a.write_chunk(enc)

        assert ref.adapter_name == "nostr-replaceable-event"
        loc = json.loads(ref.location)
        assert loc["manifest"] == "m1"
        assert a._reg[loc["token"]] == enc

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="nostr-replaceable-event",
            location=json.dumps({"token": "tok1", "event_id": "e" * 64,
                                  "manifest": "m1"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        tok = "abc123"
        a._reg[tok] = enc
        sent = []

        async def fake_publish(ev):
            sent.append(ev)

        a._publish_event = fake_publish
        ref = StoredChunkRef(
            adapter_name="nostr-replaceable-event",
            location=json.dumps({"token": tok, "event_id": "e" * 64,
                                  "manifest": "m1"}),
        )
        result = await a.delete_chunk(ref)
        assert result is True
        assert tok not in a._reg
        assert len(sent) == 1
        assert sent[0]["kind"] == 5

    async def test_list_from_cache(self):
        a = _make_adapter()
        a._reg["tok1"] = _sample_encoded("m1")
        a._reg["tok2"] = _sample_encoded("m1")
        refs = await a.list_chunks("m1")
        assert len(refs) == 2

    async def test_health_check_no_credentials(self):
        a = NostrReplaceableEventAdapter(relay_url="", privkey_hex="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["x"] = "y"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
        mock_sess.close.assert_called_once()
