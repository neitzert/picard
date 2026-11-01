import asyncio, os
import pytest
from picard.adapters.netcdf_note_adapter import NetcdfNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ETCD_HOST"),
    reason="ETCD_HOST not set",
)


@pytest.mark.skipif(not os.getenv("NETCDF_TOKEN"), reason="NETCDF_TOKEN not set")

def test_netcdf_note_round_trip():
    async def _run():
        a = NetcdfNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "netcdf-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("NETCDF_TOKEN"), reason="NETCDF_TOKEN not set")

def test_netcdf_note_health():
    async def _run():
        a = NetcdfNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
