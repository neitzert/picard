import asyncio
from picard.adapters.s3_bucket_tag_adapter import S3BucketTagAdapter


def test_s3_bucket_tag_round_trip(tmp_path):
    async def _run():
        a = S3BucketTagAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "s3-bucket-tag"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_s3_bucket_tag_health(tmp_path):
    async def _run():
        a = S3BucketTagAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
