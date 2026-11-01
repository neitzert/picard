import asyncio, os
import pytest
from picard.adapters.terraform_output_note_adapter import TerraformOutputNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TERRAFORM_OUTPUT_TOKEN"),
    reason="TERRAFORM_OUTPUT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TERRAFORM_OUTPUT_TOKEN"), reason="TERRAFORM_OUTPUT_TOKEN not set")


def test_terraform_output_note_round_trip():
    async def _run():
        a = TerraformOutputNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "terraform-output-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TERRAFORM_OUTPUT_TOKEN"), reason="TERRAFORM_OUTPUT_TOKEN not set")


def test_terraform_output_note_health():
    async def _run():
        a = TerraformOutputNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
