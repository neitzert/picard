import asyncio
from picard.adapters.framer_note_2_adapter import FramerNote2Adapter


def test_framer_note_2_round_trip(tmp_path):
    async def _run():
        a = FramerNote2Adapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "framer-note-2"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_framer_note_2_health(tmp_path):
    async def _run():
        a = FramerNote2Adapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
