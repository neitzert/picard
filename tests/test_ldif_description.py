import asyncio, os
import pytest
from picard.adapters.ldif_description_adapter import LdifDescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LDIF_TOKEN"),
    reason="LDIF_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LDIF_TOKEN"), reason="LDIF_TOKEN not set")


def test_ldif_description_round_trip():
    async def _run():
        a = LdifDescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ldif-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LDIF_TOKEN"), reason="LDIF_TOKEN not set")


def test_ldif_description_health():
    async def _run():
        a = LdifDescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
