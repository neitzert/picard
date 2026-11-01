import asyncio, os
import pytest
from picard.adapters.gcp_security_command_note_adapter import GcpSecurityCommandNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_SECURITY_COMMAND_TOKEN"),
    reason="GCP_SECURITY_COMMAND_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_SECURITY_COMMAND_TOKEN"), reason="GCP_SECURITY_COMMAND_TOKEN not set")

def test_gcp_security_command_note_round_trip():
    async def _run():
        a = GcpSecurityCommandNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-security-command-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_SECURITY_COMMAND_TOKEN"), reason="GCP_SECURITY_COMMAND_TOKEN not set")

def test_gcp_security_command_note_health():
    async def _run():
        a = GcpSecurityCommandNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
