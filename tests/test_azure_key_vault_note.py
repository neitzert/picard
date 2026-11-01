import asyncio, os
import pytest
from picard.adapters.azure_key_vault_note_adapter import AzureKeyVaultNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VAULT_ADDR"),
    reason="VAULT_ADDR not set",
)


@pytest.mark.skipif(not os.getenv("AZURE_KEY_VAULT_TOKEN"), reason="AZURE_KEY_VAULT_TOKEN not set")

def test_azure_key_vault_note_round_trip():
    async def _run():
        a = AzureKeyVaultNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "azure-key-vault-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AZURE_KEY_VAULT_TOKEN"), reason="AZURE_KEY_VAULT_TOKEN not set")

def test_azure_key_vault_note_health():
    async def _run():
        a = AzureKeyVaultNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
