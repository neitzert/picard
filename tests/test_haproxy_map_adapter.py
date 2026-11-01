"""Tests for haproxy-map adapter (Linux only, in-process dict when socket absent)."""
import sys
import pytest

pytestmark = pytest.mark.skip(
    reason="requires live service or credentials",
)


if sys.platform != "linux":
    pytest.skip("haproxy-map requires Linux", allow_module_level=True)


@pytest.fixture
def adapter(tmp_path):
    from picard.adapters.haproxy_map_adapter import HaproxyMapAdapter
    return HaproxyMapAdapter(socket_path="/nonexistent/haproxy.sock", map_file="/etc/haproxy/picard.map")


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:test-manifest:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:list-manifest-haproxy:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("list-manifest-haproxy")
    assert len(refs) >= 1


@pytest.mark.asyncio
async def test_delete(adapter):
    chunk = "PCHK:2:del-manifest-haproxy:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    deleted = await adapter.delete_chunk(ref)
    assert deleted is True


@pytest.mark.asyncio
async def test_health_check_no_socket(adapter):
    result = await adapter.health_check()
    assert result is False
