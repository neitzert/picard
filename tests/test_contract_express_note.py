import asyncio, pytest
from picard.adapters.contract_express_note_adapter import ContractExpressNoteAdapter


def test_contract_express_note_round_trip(tmp_path):
    async def _run():
        a = ContractExpressNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "contract-express-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_contract_express_note_health(tmp_path):
    async def _run():
        a = ContractExpressNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())


def test_contract_express_note_list(tmp_path):
    async def _run():
        a = ContractExpressNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "contract-express-note" for r in chunks)
    asyncio.run(_run())
