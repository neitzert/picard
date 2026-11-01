import asyncio, os
import pytest
from picard.adapters.keycloak_note_adapter import KeycloakNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KEYCLOAK_TOKEN"),
    reason="KEYCLOAK_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("KEYCLOAK_TOKEN"), reason="KEYCLOAK_TOKEN not set")

def test_keycloak_note_round_trip():
    async def _run():
        a = KeycloakNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "keycloak-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("KEYCLOAK_TOKEN"), reason="KEYCLOAK_TOKEN not set")

def test_keycloak_note_health():
    async def _run():
        a = KeycloakNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
