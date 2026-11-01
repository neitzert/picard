import pytest

from picard.adapters.bgp_community_adapter import BgpCommunityAdapter, _chunk_to_community


@pytest.mark.asyncio
async def test_write_read_delete():
    a = BgpCommunityAdapter()
    ref = await a.write_chunk("hello-bgp")
    assert ref.adapter_name == "bgp-community"
    import json
    loc = json.loads(ref.location)
    assert loc["community"].startswith("65001:")
    data = await a.read_chunk(ref)
    assert data == "hello-bgp"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks():
    a = BgpCommunityAdapter()
    ref = await a.write_chunk("bgp-manifest-abc-data")
    refs = await a.list_chunks("bgp-manifest-abc")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = BgpCommunityAdapter()
    assert await a.health_check() is True


def test_community_format():
    c = _chunk_to_community("token123", "datachunk")
    parts = c.split(":")
    assert len(parts) == 4
    assert parts[0] == "65001"
    assert all(p.isdigit() for p in parts[1:])
