import asyncio, pytest
from picard.adapters.fund_e_z_note_adapter import FundEZNoteAdapter


def test_fund_e_z_note_round_trip(tmp_path):
    async def _run():
        a = FundEZNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fund-e-z-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_fund_e_z_note_health(tmp_path):
    async def _run():
        a = FundEZNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())


def test_fund_e_z_note_list(tmp_path):
    async def _run():
        a = FundEZNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "fund-e-z-note" for r in chunks)
    asyncio.run(_run())
