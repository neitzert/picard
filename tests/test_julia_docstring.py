import asyncio
from picard.adapters.julia_docstring_adapter import JuliaDocstringAdapter


def test_julia_docstring_round_trip(tmp_path):
    async def _run():
        a = JuliaDocstringAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "julia-docstring"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_julia_docstring_health(tmp_path):
    async def _run():
        a = JuliaDocstringAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
