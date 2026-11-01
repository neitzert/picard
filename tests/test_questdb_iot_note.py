import asyncio, os
import pytest
from picard.adapters.questdb_iot_note_adapter import QuestdbIotNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("QUESTDB_IOT_TOKEN"),
    reason="QUESTDB_IOT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("QUESTDB_IOT_TOKEN"), reason="QUESTDB_IOT_TOKEN not set")


def test_questdb_iot_note_round_trip():
    async def _run():
        a = QuestdbIotNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "questdb-iot-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("QUESTDB_IOT_TOKEN"), reason="QUESTDB_IOT_TOKEN not set")


def test_questdb_iot_note_health():
    async def _run():
        a = QuestdbIotNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
