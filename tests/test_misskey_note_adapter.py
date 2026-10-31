from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.misskey_note_adapter import MisskeyNoteAdapter
from picard.adapters.base import StoredChunkRef

LIVE = pytest.mark.skipif(not os.getenv('MISSKEY_TOKEN'), reason='MISSKEY_TOKEN' + " not set")


def _adapter():
    return MisskeyNoteAdapter(access_token="test_tok", base_url="https://misskey.io")


def _ctx(status=200, jdata=None, text=""):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=jdata or {})
    resp.text = AsyncMock(return_value=text)
    resp.headers = {"Resource-ID": "hdr_id"}
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(return_value=resp)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx


def _sess(post=None, get=None, delete=None, put=None):
    s = AsyncMock()
    s.closed = False
    if post is not None:
        s.post = MagicMock(return_value=post)
    if get is not None:
        s.get = MagicMock(return_value=get)
    if delete is not None:
        s.delete = MagicMock(return_value=delete)
    if put is not None:
        s.put = MagicMock(return_value=put)
    return s


_RICH_JDATA = {
    "id": "item_1", "slug": "slug_1", "docname": "doc_1",
    "data": {"id": "item_1", "gid": "g_1"},
    "ticket": {"id": 1},
    "broadcast": {"id": "bc_1"},
    "record": {"id": "rec_1"},
    "result": {"object": {"id": "r_1"}, "id": "res_1"},
    "item": {"_id": "item_1"},
    "domain_record": {"id": 1},
    "metadata": {"id": "meta_1"},
    "createdNote": {"id": "note_1"},
    "video": {"uuid": "vid_1"},
    "TemplateId": 42,
    "conversation": {"slug": "conv_1"},
    "TemplateAlias": "tmpl_1",
}


@pytest.mark.asyncio
class TestMisskeyNoteAdapter:
    async def test_profile(self):
        a = _adapter()
        p = a.profile()
        assert p.name == 'misskey-note'
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        a = _adapter()
        chunk = "PCHK:2:manifest1:0:0:1:dGVzdA=="
        with patch("aiohttp.ClientSession") as mc:
            mc.return_value = _sess(
                post=_ctx(jdata={**_RICH_JDATA, "text": chunk}),
                get=_ctx(jdata=_RICH_JDATA),
                put=_ctx(jdata=_RICH_JDATA),
            )
            ref = await a.write_chunk(chunk)
        assert ref.adapter_name == 'misskey-note'
        result = await a.read_chunk(ref)
        assert result == chunk

    async def test_delete_chunk(self):
        a = _adapter()
        chunk = "PCHK:2:manifest2:0:0:1:dGVzdA=="
        with patch("aiohttp.ClientSession") as mc:
            mc.return_value = _sess(
                post=_ctx(jdata=_RICH_JDATA),
                get=_ctx(jdata=_RICH_JDATA),
                put=_ctx(jdata=_RICH_JDATA),
            )
            ref = await a.write_chunk(chunk)
        assert await a.delete_chunk(ref) is True
        assert isinstance(await a.delete_chunk(ref), bool)

    async def test_list_chunks(self):
        a = _adapter()
        chunk = "PCHK:2:mymfst:0:0:1:dGVzdA=="
        write_ctx = _ctx(jdata={**_RICH_JDATA, "text": chunk})
        list_ctx = _ctx(status=404)
        s = AsyncMock()
        s.closed = False
        s.post = MagicMock(side_effect=[write_ctx, list_ctx])
        s.get = MagicMock(return_value=_ctx(jdata=_RICH_JDATA))
        with patch("aiohttp.ClientSession") as mc:
            mc.return_value = s
            ref = await a.write_chunk(chunk)
        refs = await a.list_chunks("mymfst")
        assert isinstance(refs, list)

    async def test_health(self):
        a = _adapter()
        with patch("aiohttp.ClientSession") as mc:
            mc.return_value = _sess(get=_ctx(200), post=_ctx(200), put=_ctx(200))
            result = await a.health_check()
        assert isinstance(result, bool)

    @LIVE
    async def test_live_roundtrip(self):
        a = MisskeyNoteAdapter(token=os.environ["MISSKEY_TOKEN"], base_url=os.environ.get("MISSKEY_BASE_URL", "https://misskey.io"))
        chunk = "PCHK:2:live_test:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        assert ref.adapter_name == 'misskey-note'
        result = await a.read_chunk(ref)
        assert result == chunk
        await a.close()
