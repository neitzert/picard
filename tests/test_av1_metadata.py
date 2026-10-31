import asyncio
from picard.adapters.av1_metadata_adapter import Av1MetadataAdapter


def test_av1_metadata_round_trip(tmp_path):
    async def _run():
        a = Av1MetadataAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "av1-metadata"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_av1_metadata_health(tmp_path):
    async def _run():
        a = Av1MetadataAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
