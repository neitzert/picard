import asyncio, os
import pytest
from picard.adapters.postgres_extension_note_adapter import PostgresExtensionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("POSTGRES_DSN"),
    reason="POSTGRES_DSN not set",
)



@pytest.mark.skipif(not os.getenv("POSTGRES_EXTENSION_TOKEN"), reason="POSTGRES_EXTENSION_TOKEN not set")


def test_postgres_extension_note_round_trip():
    async def _run():
        a = PostgresExtensionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "postgres-extension-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("POSTGRES_EXTENSION_TOKEN"), reason="POSTGRES_EXTENSION_TOKEN not set")


def test_postgres_extension_note_health():
    async def _run():
        a = PostgresExtensionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
