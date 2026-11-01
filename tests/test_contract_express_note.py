import asyncio, os
import pytest, pytest
from picard.adapters.contract_express_note_adapter import ContractExpressNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CONTRACT_EXPRESS_TOKEN"),
    reason="CONTRACT_EXPRESS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CONTRACT_EXPRESS_TOKEN"), reason="CONTRACT_EXPRESS_TOKEN not set")


def test_contract_express_note_round_trip():
    async def _run():
        a = ContractExpressNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "contract-express-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CONTRACT_EXPRESS_TOKEN"), reason="CONTRACT_EXPRESS_TOKEN not set")


def test_contract_express_note_health():
    async def _run():
        a = ContractExpressNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CONTRACT_EXPRESS_TOKEN"), reason="CONTRACT_EXPRESS_TOKEN not set")


def test_contract_express_note_list():
    async def _run():
        a = ContractExpressNoteAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "contract-express-note" for r in chunks)
    asyncio.run(_run())
