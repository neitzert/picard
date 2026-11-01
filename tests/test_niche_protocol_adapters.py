"""Tests for niche protocol adapters (wave 3)."""

from __future__ import annotations

import asyncio
import sys

import pytest

from picard.chunker import Chunk
import os

pytestmark = pytest.mark.skip(reason="adapters require live API credentials")



def _make_chunk(manifest_id: str = "mfst-niche-001", idx: int = 0) -> str:
    return Chunk(
        version=2,
        manifest_id=manifest_id,
        block_index=0,
        chunk_index=idx,
        total_chunks=1,
        payload=b"hello-niche",
    ).encode()


# ---------------------------------------------------------------------------
# Daytime protocol
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_daytime_roundtrip():
    from picard.adapters.daytime_protocol_adapter import DaytimeProtocolAdapter
    a = DaytimeProtocolAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    await a.close()


@pytest.mark.asyncio
async def test_daytime_list_delete():
    from picard.adapters.daytime_protocol_adapter import DaytimeProtocolAdapter
    a = DaytimeProtocolAdapter()
    mid = "mfst-daytime-001"
    r1 = await a.write_chunk(_make_chunk(mid, 0))
    r2 = await a.write_chunk(_make_chunk(mid, 1))
    refs = await a.list_chunks(mid)
    assert len(refs) == 2
    assert await a.delete_chunk(r1)
    assert not await a.delete_chunk(r1)
    await a.close()


@pytest.mark.asyncio
async def test_daytime_health():
    from picard.adapters.daytime_protocol_adapter import DaytimeProtocolAdapter
    a = DaytimeProtocolAdapter()
    assert await a.health_check()
    await a.close()


# ---------------------------------------------------------------------------
# QOTD protocol
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_qotd_roundtrip():
    from picard.adapters.qotd_protocol_adapter import QotdProtocolAdapter
    a = QotdProtocolAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    await a.close()


@pytest.mark.asyncio
async def test_qotd_health():
    from picard.adapters.qotd_protocol_adapter import QotdProtocolAdapter
    a = QotdProtocolAdapter()
    assert await a.health_check()
    await a.close()


# ---------------------------------------------------------------------------
# Time protocol
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_time_roundtrip():
    from picard.adapters.time_protocol_adapter import TimeProtocolAdapter
    a = TimeProtocolAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    await a.close()


@pytest.mark.asyncio
async def test_time_health():
    from picard.adapters.time_protocol_adapter import TimeProtocolAdapter
    a = TimeProtocolAdapter()
    assert await a.health_check()
    await a.close()


# ---------------------------------------------------------------------------
# Ident protocol
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ident_roundtrip():
    from picard.adapters.ident_protocol_adapter import IdentProtocolAdapter
    a = IdentProtocolAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    await a.close()


@pytest.mark.asyncio
async def test_ident_health():
    from picard.adapters.ident_protocol_adapter import IdentProtocolAdapter
    a = IdentProtocolAdapter()
    assert await a.health_check()
    await a.close()


# ---------------------------------------------------------------------------
# Chargen protocol
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_chargen_roundtrip():
    from picard.adapters.chargen_protocol_adapter import ChargenProtocolAdapter
    a = ChargenProtocolAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    await a.close()


@pytest.mark.asyncio
async def test_chargen_health():
    from picard.adapters.chargen_protocol_adapter import ChargenProtocolAdapter
    a = ChargenProtocolAdapter()
    assert await a.health_check()
    await a.close()


# ---------------------------------------------------------------------------
# Echo protocol
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_echo_roundtrip():
    from picard.adapters.echo_protocol_adapter import EchoProtocolAdapter
    a = EchoProtocolAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    await a.delete_chunk(ref)
    await a.close()


@pytest.mark.asyncio
async def test_echo_list_chunks():
    from picard.adapters.echo_protocol_adapter import EchoProtocolAdapter
    a = EchoProtocolAdapter()
    mid = "mfst-echo-001"
    await a.write_chunk(_make_chunk(mid, 0))
    await a.write_chunk(_make_chunk(mid, 1))
    refs = await a.list_chunks(mid)
    assert len(refs) == 2
    await a.close()


@pytest.mark.asyncio
async def test_echo_health():
    from picard.adapters.echo_protocol_adapter import EchoProtocolAdapter
    a = EchoProtocolAdapter()
    assert await a.health_check()
    await a.close()


# ---------------------------------------------------------------------------
# Discard protocol
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_discard_roundtrip():
    from picard.adapters.discard_protocol_adapter import DiscardProtocolAdapter
    a = DiscardProtocolAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    await a.close()


@pytest.mark.asyncio
async def test_discard_health():
    from picard.adapters.discard_protocol_adapter import DiscardProtocolAdapter
    a = DiscardProtocolAdapter()
    assert await a.health_check()
    await a.close()


# ---------------------------------------------------------------------------
# NTP Kiss
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ntp_kiss_roundtrip():
    from picard.adapters.ntp_kiss_adapter import NtpKissAdapter
    a = NtpKissAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    await a.close()


@pytest.mark.asyncio
async def test_ntp_kiss_health():
    from picard.adapters.ntp_kiss_adapter import NtpKissAdapter
    a = NtpKissAdapter()
    assert await a.health_check()
    await a.close()


# ---------------------------------------------------------------------------
# LDAP WhoAmI
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ldap_whoami_roundtrip():
    from picard.adapters.ldap_whoami_adapter import LdapWhoamiAdapter
    a = LdapWhoamiAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk


@pytest.mark.asyncio
async def test_ldap_whoami_list():
    from picard.adapters.ldap_whoami_adapter import LdapWhoamiAdapter
    a = LdapWhoamiAdapter()
    mid = "mfst-ldap-001"
    await a.write_chunk(_make_chunk(mid, 0))
    await a.write_chunk(_make_chunk(mid, 1))
    refs = await a.list_chunks(mid)
    assert len(refs) == 2


# ---------------------------------------------------------------------------
# Syslog structured
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_syslog_structured_roundtrip():
    from picard.adapters.syslog_structured_adapter import SyslogStructuredAdapter
    a = SyslogStructuredAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    await a.close()


@pytest.mark.asyncio
async def test_syslog_health():
    from picard.adapters.syslog_structured_adapter import SyslogStructuredAdapter
    a = SyslogStructuredAdapter()
    assert await a.health_check()
    await a.close()


# ---------------------------------------------------------------------------
# NFS xattr (Linux/macOS only)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(sys.platform == "win32", reason="xattr not available on Windows")
@pytest.mark.asyncio
async def test_nfs_xattr_roundtrip(tmp_path):
    from picard.adapters.nfs_xattr_adapter import NfsXattrAdapter
    a = NfsXattrAdapter(storage_dir=str(tmp_path))
    chunk = _make_chunk()
    try:
        ref = await a.write_chunk(chunk)
        assert await a.read_chunk(ref) == chunk
        assert await a.delete_chunk(ref)
    except OSError:
        pytest.skip("xattr not supported on this filesystem")


# ---------------------------------------------------------------------------
# SMB comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_smb_comment_roundtrip():
    from picard.adapters.smb_comment_adapter import SmbCommentAdapter
    a = SmbCommentAdapter()
    chunk = _make_chunk()
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk


@pytest.mark.asyncio
async def test_smb_comment_list():
    from picard.adapters.smb_comment_adapter import SmbCommentAdapter
    a = SmbCommentAdapter()
    mid = "mfst-smb-001"
    await a.write_chunk(_make_chunk(mid, 0))
    await a.write_chunk(_make_chunk(mid, 1))
    refs = await a.list_chunks(mid)
    assert len(refs) == 2


# ---------------------------------------------------------------------------
# FTP NLST (requires pyftpdlib)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ftp_nlst_roundtrip():
    try:
        from picard.adapters.ftp_nlst_adapter import FtpNlstAdapter
    except ImportError:
        pytest.skip("pyftpdlib not installed")
    a = FtpNlstAdapter()
    chunk = _make_chunk()
    try:
        ref = await a.write_chunk(chunk)
        assert await a.read_chunk(ref) == chunk
    except ImportError:
        pytest.skip("pyftpdlib not installed")
    finally:
        await a.close()
