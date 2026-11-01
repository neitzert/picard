import asyncio, os
import pytest
from picard.adapters.linode_object_note_adapter import LinodeObjectNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LINODE_OBJ_ACCESS_KEY"),
    reason="LINODE_OBJ_ACCESS_KEY not set",
)



@pytest.mark.skipif(not os.getenv("LINODE_OBJECT_TOKEN"), reason="LINODE_OBJECT_TOKEN not set")


def test_linode_object_note_round_trip():
    async def _run():
        a = LinodeObjectNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "linode-object-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LINODE_OBJECT_TOKEN"), reason="LINODE_OBJECT_TOKEN not set")


def test_linode_object_note_health():
    async def _run():
        a = LinodeObjectNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
