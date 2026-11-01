import pytest

pytest.importorskip("picard.adapters.nftables_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.nftables_adapter import NftablesAdapter


@pytest.mark.asyncio
async def test_write_read_delete():
    a = NftablesAdapter()
    ref = await a.write_chunk("hello-nftables")
    assert ref.adapter_name == "nftables"
    data = await a.read_chunk(ref)
    assert data == "hello-nftables"
    ok = await a.delete_chunk(ref)
    assert ok


@pytest.mark.asyncio
async def test_list_chunks():
    a = NftablesAdapter()
    ref = await a.write_chunk("nft-manifest-abc-data")
    refs = await a.list_chunks("nft-manifest-abc")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = NftablesAdapter()
    result = await a.health_check()
    assert isinstance(result, bool)
