"""Tests for rtp adapter (loopback UDP, no external services)."""
from __future__ import annotations

import asyncio
import socket
import struct

import pytest

from picard.adapters.rtp_adapter import RtpAdapter


def _enc(mid="m1", idx=0):
    from picard.chunker import Chunk
    return Chunk(
        version=1, manifest_id=mid, block_index=0, chunk_index=idx,
        total_chunks=1, payload=b"test",
    ).encode()


def _free_udp_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture
def receiver():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    sock.settimeout(2.0)
    yield sock
    sock.close()


def _drain(sock, n):
    return [sock.recvfrom(4096) for _ in range(n)]


@pytest.mark.asyncio
class TestRtpAdapter:
    async def test_profile(self):
        a = RtpAdapter("127.0.0.1", 9)
        assert a.profile().name == "rtp"
        assert a.profile().max_chunk_bytes > 0

    async def test_packet_on_the_wire(self, receiver):
        a = RtpAdapter("127.0.0.1", receiver.getsockname()[1], payload_type=96)
        enc = _enc()
        await a.write_chunk(enc)
        data, _ = receiver.recvfrom(4096)
        b0, b1, seq, ts, ssrc = struct.unpack("!BBHII", data[:12])
        assert b0 == 0x80
        assert b1 == 96
        assert seq == 0
        assert ts == 0
        assert ssrc == a._ssrc
        assert data[12:] == enc.encode("utf-8")
        await a.close()

    async def test_write_read_delete_list(self, receiver):
        a = RtpAdapter("127.0.0.1", receiver.getsockname()[1])
        enc = _enc("tgt")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        assert [r.location for r in await a.list_chunks("tgt")] == [ref.location]
        assert await a.delete_chunk(ref) is True
        assert await a.delete_chunk(ref) is False
        with pytest.raises(KeyError):
            await a.read_chunk(ref)
        await a.close()

    async def test_concurrent_writes_get_unique_sequence_numbers(self, receiver):
        a = RtpAdapter("127.0.0.1", receiver.getsockname()[1])
        n = 50
        await asyncio.gather(*[a.write_chunk(_enc("c", i)) for i in range(n)])
        seqs = [struct.unpack("!H", d[2:4])[0] for d, _ in _drain(receiver, n)]
        assert sorted(seqs) == list(range(n))
        await a.close()

    async def test_fixed_src_port_survives_concurrent_writes(self, receiver):
        src = _free_udp_port()
        a = RtpAdapter("127.0.0.1", receiver.getsockname()[1], src_port=src)
        n = 20
        results = await asyncio.gather(
            *[a.write_chunk(_enc("c", i)) for i in range(n)],
            return_exceptions=True,
        )
        assert not [r for r in results if isinstance(r, Exception)]
        for _, addr in _drain(receiver, n):
            assert addr[1] == src
        await a.close()

    async def test_never_binds_wildcard(self, receiver, monkeypatch):
        bound = []
        real_bind = socket.socket.bind

        def spy(self, addr):
            bound.append(addr)
            return real_bind(self, addr)

        monkeypatch.setattr(socket.socket, "bind", spy, raising=False)
        src = _free_udp_port()
        a = RtpAdapter("127.0.0.1", receiver.getsockname()[1], src_port=src)
        await a.write_chunk(_enc())
        await a.close()
        rtp_binds = [b for b in bound if b[1] == src]
        assert rtp_binds, "expected the adapter to bind its source port"
        assert all(host not in ("", "0.0.0.0", "::") for host, _ in rtp_binds)
        assert rtp_binds[0][0] == "127.0.0.1"

    async def test_bind_host_override(self, receiver):
        src = _free_udp_port()
        a = RtpAdapter(
            "127.0.0.1", receiver.getsockname()[1],
            src_port=src, bind_host="127.0.0.1",
        )
        await a.write_chunk(_enc())
        _, addr = receiver.recvfrom(4096)
        assert addr == ("127.0.0.1", src)
        await a.close()

    async def test_no_bind_without_src_port(self, receiver):
        a = RtpAdapter("127.0.0.1", receiver.getsockname()[1])
        await a.write_chunk(_enc())
        assert a._sock is not None
        assert a._sock.getsockname()[1] != 0  # ephemeral port assigned on send
        _, addr = receiver.recvfrom(4096)
        assert addr[0] == "127.0.0.1"
        await a.close()

    async def test_close_then_reuse(self, receiver):
        a = RtpAdapter("127.0.0.1", receiver.getsockname()[1])
        await a.write_chunk(_enc("a"))
        await a.close()
        assert a._sock is None
        await a.write_chunk(_enc("b"))
        assert len(_drain(receiver, 2)) == 2
        await a.close()

    async def test_capacity_and_health(self, receiver):
        a = RtpAdapter("127.0.0.1", receiver.getsockname()[1])
        assert await a.health_check() is True
        await a.write_chunk(_enc())
        cap = await a.capacity()
        assert cap["chunk_count"] == 1 and cap["used_bytes"] > 0
        await a.close()
