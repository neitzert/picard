import asyncio
from picard.adapters.visibility_erp_note_adapter import VisibilityErpNoteAdapter


def test_visibility_erp_note_round_trip(tmp_path):
    async def _run():
        a = VisibilityErpNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "visibility-erp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_visibility_erp_note_health(tmp_path):
    async def _run():
        a = VisibilityErpNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
