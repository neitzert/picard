import asyncio
from picard.adapters.perl_pod_adapter import PerlPodAdapter


def test_perl_pod_round_trip(tmp_path):
    async def _run():
        a = PerlPodAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "perl-pod"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_perl_pod_health(tmp_path):
    async def _run():
        a = PerlPodAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
