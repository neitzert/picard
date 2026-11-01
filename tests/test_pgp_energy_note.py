import asyncio, os
import pytest
from picard.adapters.pgp_energy_note_adapter import PgpEnergyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PGP_ENERGY_TOKEN"),
    reason="PGP_ENERGY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PGP_ENERGY_TOKEN"), reason="PGP_ENERGY_TOKEN not set")


def test_pgp_energy_note_round_trip():
    async def _run():
        a = PgpEnergyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pgp-energy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PGP_ENERGY_TOKEN"), reason="PGP_ENERGY_TOKEN not set")


def test_pgp_energy_note_health():
    async def _run():
        a = PgpEnergyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
