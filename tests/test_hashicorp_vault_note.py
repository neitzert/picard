import asyncio, os
import pytest
from picard.adapters.hashicorp_vault_note_adapter import HashicorpVaultNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VAULT_ADDR"),
    reason="VAULT_ADDR not set",
)



@pytest.mark.skipif(not os.getenv("HASHICORP_VAULT_TOKEN"), reason="HASHICORP_VAULT_TOKEN not set")


def test_hashicorp_vault_note_round_trip():
    async def _run():
        a = HashicorpVaultNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hashicorp-vault-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HASHICORP_VAULT_TOKEN"), reason="HASHICORP_VAULT_TOKEN not set")


def test_hashicorp_vault_note_health():
    async def _run():
        a = HashicorpVaultNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
