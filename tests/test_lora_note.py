import asyncio, os
import pytest
from picard.adapters.lora_note_adapter import LoraNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SERIAL_PORT"),
    reason="SERIAL_PORT not set",
)



@pytest.mark.skipif(not os.getenv("LORA_TOKEN"), reason="LORA_TOKEN not set")


def test_lora_note_round_trip():
    async def _run():
        a = LoraNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lora-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LORA_TOKEN"), reason="LORA_TOKEN not set")


def test_lora_note_health():
    async def _run():
        a = LoraNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
