import asyncio
from picard.adapters.pem_comment_adapter import PemCommentAdapter


def test_pem_comment_round_trip(tmp_path):
    async def _run():
        a = PemCommentAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pem-comment"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_pem_comment_health(tmp_path):
    async def _run():
        a = PemCommentAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
