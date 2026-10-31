import asyncio
from picard.adapters.d_ddoc_adapter import DDdocAdapter


def test_d_ddoc_round_trip(tmp_path):
    async def _run():
        a = DDdocAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "d-ddoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_d_ddoc_health(tmp_path):
    async def _run():
        a = DDdocAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
