"""Tests for extended DNS adapters (NAPTR, URI, SSHFP, LOC, TLSA, CNAME-chain).

Live tests are credential-guarded.  Offline tests use in-process registry only.
"""
import os
import pytest

_SKIP = pytest.mark.skipif(not os.getenv("DNS_ZONE"), reason="DNS_ZONE not set")


# --- NAPTR ---

@pytest.fixture
def naptr_adapter():
    from picard.adapters.dns_naptr_adapter import DNSNAPTRAdapter
    return DNSNAPTRAdapter(
        zone_name=os.getenv("DNS_ZONE", "example.com"),
        aws_access_key=os.getenv("AWS_ACCESS_KEY_ID", ""),
        aws_secret_key=os.getenv("AWS_SECRET_ACCESS_KEY", ""),
    )


def test_naptr_profile(naptr_adapter):
    p = naptr_adapter.profile()
    assert p.name == "dns-naptr"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_naptr_health_check():
    pytest.importorskip("dns.resolver", reason="dnspython not installed")
    from picard.adapters.dns_naptr_adapter import DNSNAPTRAdapter
    a = DNSNAPTRAdapter(zone_name="example.com")
    assert await a.health_check()


@pytest.mark.asyncio
@_SKIP
async def test_naptr_roundtrip(naptr_adapter):
    chunk = "PCHK:2:manifest_naptr:1:1:1:dGVzdA"
    ref = await naptr_adapter.write_chunk(chunk)
    result = await naptr_adapter.read_chunk(ref)
    assert result == chunk
    await naptr_adapter.delete_chunk(ref)


# --- URI ---

@pytest.fixture
def uri_adapter():
    from picard.adapters.dns_uri_adapter import DNSURIAdapter
    return DNSURIAdapter(
        zone_name=os.getenv("DNS_ZONE", "example.com"),
        aws_access_key=os.getenv("AWS_ACCESS_KEY_ID", ""),
        aws_secret_key=os.getenv("AWS_SECRET_ACCESS_KEY", ""),
    )


def test_uri_profile(uri_adapter):
    p = uri_adapter.profile()
    assert p.name == "dns-uri-record"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_uri_health_check():
    pytest.importorskip("dns.resolver", reason="dnspython not installed")
    from picard.adapters.dns_uri_adapter import DNSURIAdapter
    a = DNSURIAdapter(zone_name="example.com")
    assert await a.health_check()


# --- SSHFP ---

@pytest.fixture
def sshfp_adapter():
    from picard.adapters.dns_sshfp_adapter import DNSSSHFPAdapter
    return DNSSSHFPAdapter(
        zone_name=os.getenv("DNS_ZONE", "example.com"),
        aws_access_key=os.getenv("AWS_ACCESS_KEY_ID", ""),
        aws_secret_key=os.getenv("AWS_SECRET_ACCESS_KEY", ""),
    )


def test_sshfp_profile(sshfp_adapter):
    p = sshfp_adapter.profile()
    assert p.name == "dns-sshfp"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_sshfp_health_check():
    pytest.importorskip("dns.resolver", reason="dnspython not installed")
    from picard.adapters.dns_sshfp_adapter import DNSSSHFPAdapter
    a = DNSSSHFPAdapter(zone_name="example.com")
    assert await a.health_check()


def test_sshfp_slice_encoding():
    from picard.adapters.dns_sshfp_adapter import DNSSSHFPAdapter
    a = DNSSSHFPAdapter(zone_name="example.com")
    payload = b"hello world 12345"
    records = a._build_records(payload)
    assert len(records) == 1  # 17 bytes <= 20 per record
    assert records[0].startswith("1 1 ")


# --- LOC ---

@pytest.fixture
def loc_adapter():
    from picard.adapters.dns_loc_adapter import DNSLOCAdapter
    return DNSLOCAdapter(
        zone_name=os.getenv("DNS_ZONE", "example.com"),
        aws_access_key=os.getenv("AWS_ACCESS_KEY_ID", ""),
        aws_secret_key=os.getenv("AWS_SECRET_ACCESS_KEY", ""),
    )


def test_loc_profile(loc_adapter):
    p = loc_adapter.profile()
    assert p.name == "dns-loc"
    assert p.persistent is True


# --- TLSA ---

@pytest.fixture
def tlsa_adapter():
    from picard.adapters.dns_tlsa_adapter import DNSTLSAAdapter
    return DNSTLSAAdapter(
        zone_name=os.getenv("DNS_ZONE", "example.com"),
        aws_access_key=os.getenv("AWS_ACCESS_KEY_ID", ""),
        aws_secret_key=os.getenv("AWS_SECRET_ACCESS_KEY", ""),
    )


def test_tlsa_profile(tlsa_adapter):
    p = tlsa_adapter.profile()
    assert p.name == "dns-tlsa"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_tlsa_health_check():
    pytest.importorskip("dns.resolver", reason="dnspython not installed")
    from picard.adapters.dns_tlsa_adapter import DNSTLSAAdapter
    a = DNSTLSAAdapter(zone_name="example.com")
    assert await a.health_check()


# --- CNAME chain ---

@pytest.fixture
def cname_adapter():
    from picard.adapters.dns_cname_chain_adapter import DNSCNAMEChainAdapter
    return DNSCNAMEChainAdapter(
        zone_name=os.getenv("DNS_ZONE", "example.com"),
        aws_access_key=os.getenv("AWS_ACCESS_KEY_ID", ""),
        aws_secret_key=os.getenv("AWS_SECRET_ACCESS_KEY", ""),
    )


def test_cname_profile(cname_adapter):
    p = cname_adapter.profile()
    assert p.name == "dns-cname-chain"
    assert p.persistent is True


def test_cname_builds_correct_labels(cname_adapter):
    chunk = "PCHK:2:m:1:1:1:dA"
    pairs = cname_adapter._build_cnames("abc123", chunk)
    assert len(pairs) >= 1
    for rname, target in pairs:
        assert target.endswith(".picard-cname.invalid.")
        label = target.split(".")[0]
        assert len(label) <= 63


@pytest.mark.asyncio
async def test_cname_in_process_roundtrip(cname_adapter):
    """Verifies in-process registry read works without DNS."""
    chunk = "PCHK:2:manifest_cname:1:1:1:dGVzdA"
    # Manually inject into registry to test read without live DNS
    import hashlib
    payload = chunk.encode("utf-8")
    chunk_id = hashlib.sha256(payload).hexdigest()[:16]
    location = f"dns-cname-chain://{chunk_id}.example.com|1"
    cname_adapter._registry[location] = chunk
    from picard.adapters.base import StoredChunkRef
    ref = StoredChunkRef(adapter_name="dns-cname-chain", location=location)
    result = await cname_adapter.read_chunk(ref)
    assert result == chunk
