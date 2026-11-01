import asyncio, os
import pytest
from picard.adapters.chef_recipe_note_adapter import ChefRecipeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CHEF_RECIPE_TOKEN"),
    reason="CHEF_RECIPE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CHEF_RECIPE_TOKEN"), reason="CHEF_RECIPE_TOKEN not set")


def test_chef_recipe_note_round_trip():
    async def _run():
        a = ChefRecipeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "chef-recipe-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CHEF_RECIPE_TOKEN"), reason="CHEF_RECIPE_TOKEN not set")


def test_chef_recipe_note_health():
    async def _run():
        a = ChefRecipeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
