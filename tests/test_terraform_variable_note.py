import asyncio, os
import pytest
from picard.adapters.terraform_variable_note_adapter import TerraformVariableNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TERRAFORM_VARIABLE_TOKEN"),
    reason="TERRAFORM_VARIABLE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TERRAFORM_VARIABLE_TOKEN"), reason="TERRAFORM_VARIABLE_TOKEN not set")


def test_terraform_variable_note_round_trip():
    async def _run():
        a = TerraformVariableNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "terraform-variable-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TERRAFORM_VARIABLE_TOKEN"), reason="TERRAFORM_VARIABLE_TOKEN not set")


def test_terraform_variable_note_health():
    async def _run():
        a = TerraformVariableNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
