"""Tests for notion_database_row_adapter."""
import os
import asyncio
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("NOTION_API_KEY"),
    reason="NOTION_API_KEY not set",
)

from picard.adapters.notion_database_row_adapter import NotionDatabaseRowAdapter

CHUNK = "PCHK:2:notiondbmanifest:0:0:1:aGVsbG93b3JsZA=="


@pytest.fixture
def adapter():
    return NotionDatabaseRowAdapter(
        api_key=os.getenv("NOTION_API_KEY", ""),
        database_id=os.getenv("NOTION_DATABASE_ID", ""),
    )


def test_roundtrip(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        result = await adapter.read_chunk(ref)
        assert result == CHUNK
    asyncio.run(run())


def test_list_chunks(adapter):
    async def run():
        await adapter.write_chunk(CHUNK)
        refs = await adapter.list_chunks("notiondbmanifest")
        assert len(refs) >= 1
    asyncio.run(run())


def test_health_check(adapter):
    async def run():
        return await adapter.health_check()
    # Just check it doesn't crash
    asyncio.run(run())
