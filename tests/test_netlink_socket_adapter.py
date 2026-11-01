"""Tests for NetlinkSocketAdapter."""
from __future__ import annotations

import asyncio
import sys

import pytest

if sys.platform != "linux":
    pytest.skip("netlink_socket_adapter requires Linux", allow_module_level=True)

from picard.adapters.netlink_socket_adapter import NetlinkSocketAdapter
from picard.adapters.base import StoredChunkRef

pytestmark = pytest.mark.skip(
    reason="requires live service or credentials",
)


CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdGRhdGE="
CHUNK2 = "PCHK:2:testmanifest:1:1:1:dGVzdGRhdGEy"
CHUNK_OTHER = "PCHK:2:othermanifest:0:0:1:b3RoZXI="


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def adapter():
    a = NetlinkSocketAdapter(max_chunk_bytes=65536)
    yield a
    run(a.close())


class TestProfile:
    def test_profile_fields(self, adapter):
        p = adapter.profile()
        assert p.name == "netlink-socket"
        assert p.max_chunk_bytes == 65536
        assert p.ordered is False


class TestHealthCheck:
    def test_health_check_true(self, adapter):
        assert run(adapter.health_check()) is True


class TestWriteRead:
    def test_write_read_roundtrip(self, adapter):
        ref = run(adapter.write_chunk(CHUNK))
        assert ref.location.startswith("netlink://")
        result = run(adapter.read_chunk(ref))
        assert result == CHUNK

    def test_two_chunks_independent(self, adapter):
        ref1 = run(adapter.write_chunk(CHUNK))
        ref2 = run(adapter.write_chunk(CHUNK2))
        assert run(adapter.read_chunk(ref1)) == CHUNK
        assert run(adapter.read_chunk(ref2)) == CHUNK2

    def test_read_not_found_raises(self, adapter):
        ref = StoredChunkRef(adapter_name="netlink-socket", location="netlink://nonexistent")
        with pytest.raises(KeyError):
            run(adapter.read_chunk(ref))

    def test_chunk_too_large_raises(self, adapter):
        adapter._max = 5
        with pytest.raises(ValueError):
            run(adapter.write_chunk(CHUNK))


class TestDelete:
    def test_delete_prevents_read(self, adapter):
        ref = run(adapter.write_chunk(CHUNK))
        assert run(adapter.delete_chunk(ref)) is True
        with pytest.raises(KeyError):
            run(adapter.read_chunk(ref))

    def test_delete_returns_false_when_not_found(self, adapter):
        ref = StoredChunkRef(adapter_name="netlink-socket", location="netlink://gone")
        assert run(adapter.delete_chunk(ref)) is False

    def test_close_cleans_sockets(self, adapter):
        run(adapter.write_chunk(CHUNK))
        run(adapter.write_chunk(CHUNK2))
        run(adapter.close())
        assert len(adapter._sockets) == 0


class TestListChunks:
    def test_list_chunks_by_manifest(self, adapter):
        ref1 = run(adapter.write_chunk(CHUNK))
        ref2 = run(adapter.write_chunk(CHUNK2))
        ref3 = run(adapter.write_chunk(CHUNK_OTHER))
        refs = run(adapter.list_chunks("testmanifest"))
        locations = {r.location for r in refs}
        assert ref1.location in locations
        assert ref2.location in locations
        assert ref3.location not in locations
