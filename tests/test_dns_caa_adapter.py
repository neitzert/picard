"""Tests for DNSCAAAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("AWS_ROUTE53_ZONE_NAME"),
    reason="AWS_ROUTE53_ZONE_NAME not set (requires Route53 zone access)",
)


@pytest.fixture
def adapter():
    from picard.adapters.dns_caa_adapter import DNSCAAAdapter
    return DNSCAAAdapter(
        zone_name=os.getenv("AWS_ROUTE53_ZONE_NAME", ""),
        zone_id=os.getenv("AWS_ROUTE53_ZONE_ID", ""),
        aws_access_key=os.getenv("AWS_ACCESS_KEY_ID", ""),
        aws_secret_key=os.getenv("AWS_SECRET_ACCESS_KEY", ""),
        aws_region=os.getenv("AWS_REGION", "us-east-1"),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "dns-caa-record"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_delete(adapter):
    chunk = "PCHK:2:caa_test:1:1:1:dA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("dns-caa-record://")
    assert await adapter.delete_chunk(ref)
