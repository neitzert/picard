import pytest
import os

from picard.adapters.dhcp_lease_adapter import DhcpLeaseAdapter


@pytest.mark.asyncio
async def test_write_read_delete(tmp_path, monkeypatch):
    lease_file = tmp_path / "dhcp.leases"
    monkeypatch.setattr("picard.adapters.dhcp_lease_adapter._LEASE_FILE", lease_file)
    a = DhcpLeaseAdapter()
    ref = await a.write_chunk("hello-dhcp")
    assert ref.adapter_name == "dhcp-lease"
    data = await a.read_chunk(ref)
    assert data == "hello-dhcp"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks(tmp_path, monkeypatch):
    lease_file = tmp_path / "dhcp.leases"
    monkeypatch.setattr("picard.adapters.dhcp_lease_adapter._LEASE_FILE", lease_file)
    a = DhcpLeaseAdapter()
    ref = await a.write_chunk("dhcp-manifest-xyz-data")
    refs = await a.list_chunks("dhcp-manifest-xyz")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check(tmp_path, monkeypatch):
    lease_file = tmp_path / "dhcp.leases"
    monkeypatch.setattr("picard.adapters.dhcp_lease_adapter._LEASE_FILE", lease_file)
    a = DhcpLeaseAdapter()
    assert await a.health_check() is True
