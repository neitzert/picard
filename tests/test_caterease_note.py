import asyncio, pytest
from picard.adapters.caterease_note_adapter import CatereaseNoteAdapter


def test_caterease_note_round_trip(tmp_path):
    async def _run():
        a = CatereaseNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "caterease-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_caterease_note_health(tmp_path):
    async def _run():
        a = CatereaseNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())


def test_caterease_note_list(tmp_path):
    async def _run():
        a = CatereaseNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "caterease-note" for r in chunks)
    asyncio.run(_run())
