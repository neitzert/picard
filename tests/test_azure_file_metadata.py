import asyncio
from picard.adapters.azure_file_metadata_adapter import AzureFileMetadataAdapter


def test_azure_file_metadata_round_trip(tmp_path):
    async def _run():
        a = AzureFileMetadataAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "azure-file-metadata"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_azure_file_metadata_health(tmp_path):
    async def _run():
        a = AzureFileMetadataAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
