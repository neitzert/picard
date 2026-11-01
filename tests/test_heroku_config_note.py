import asyncio, os
import pytest
from picard.adapters.heroku_config_note_adapter import HerokuConfigNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HEROKU_CONFIG_TOKEN"),
    reason="HEROKU_CONFIG_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("HEROKU_CONFIG_TOKEN"), reason="HEROKU_CONFIG_TOKEN not set")


def test_heroku_config_note_round_trip():
    async def _run():
        a = HerokuConfigNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "heroku-config-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HEROKU_CONFIG_TOKEN"), reason="HEROKU_CONFIG_TOKEN not set")


def test_heroku_config_note_health():
    async def _run():
        a = HerokuConfigNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
