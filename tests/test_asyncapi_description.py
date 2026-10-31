import asyncio
from picard.adapters.asyncapi_description_adapter import AsyncapiDescriptionAdapter


def test_asyncapi_description_round_trip(tmp_path):
    async def _run():
        a = AsyncapiDescriptionAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "asyncapi-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_asyncapi_description_health(tmp_path):
    async def _run():
        a = AsyncapiDescriptionAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
