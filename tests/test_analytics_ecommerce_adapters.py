"""Tests for analytics and e-commerce adapters (wave 3).

Live tests skip unless relevant env vars are set.
"""
from __future__ import annotations

import os
import pytest

# ---------------------------------------------------------------------------
# PostHog
# ---------------------------------------------------------------------------
pytestmark_posthog = pytest.mark.skipif(
    not os.getenv("POSTHOG_API_KEY"), reason="POSTHOG_API_KEY not set"
)


@pytest.mark.skipif(not os.getenv("POSTHOG_API_KEY"), reason="POSTHOG_API_KEY not set")
@pytest.mark.asyncio
async def test_posthog_roundtrip():
    from picard.adapters.posthog_event_adapter import PosthogEventAdapter
    adapter = PosthogEventAdapter(os.environ["POSTHOG_API_KEY"])
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


@pytest.mark.skipif(not os.getenv("POSTHOG_API_KEY"), reason="POSTHOG_API_KEY not set")
@pytest.mark.asyncio
async def test_posthog_list():
    from picard.adapters.posthog_event_adapter import PosthogEventAdapter
    adapter = PosthogEventAdapter(os.environ["POSTHOG_API_KEY"])
    from picard.chunk import Chunk
    encoded = Chunk(manifest_id="mani_posthog", block_index=0, chunk_index=0, total_chunks=1, payload=b"hi").encode()
    ref = await adapter.write_chunk(encoded)
    refs = await adapter.list_chunks("mani_posthog")
    assert any(r.location == ref.location for r in refs)
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Heap
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("HEAP_APP_ID"), reason="HEAP_APP_ID not set")
@pytest.mark.asyncio
async def test_heap_roundtrip():
    from picard.adapters.heap_event_adapter import HeapEventAdapter
    adapter = HeapEventAdapter(os.environ["HEAP_APP_ID"])
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


@pytest.mark.skipif(os.getenv("HEAP_APP_ID"), reason="skip when live creds present")
def test_heap_health_check_no_creds():
    from picard.adapters.heap_event_adapter import HeapEventAdapter
    adapter = HeapEventAdapter("fake_app_id")
    import asyncio
    result = asyncio.get_event_loop().run_until_complete(adapter.health_check())
    assert result is True  # health check is just a truthy check on app_id


# ---------------------------------------------------------------------------
# Plausible
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("PLAUSIBLE_API_KEY"), reason="PLAUSIBLE_API_KEY not set")
@pytest.mark.asyncio
async def test_plausible_roundtrip():
    from picard.adapters.plausible_event_adapter import PlausibleEventAdapter
    adapter = PlausibleEventAdapter(os.environ["PLAUSIBLE_API_KEY"], os.environ["PLAUSIBLE_SITE_ID"])
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Umami
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("UMAMI_URL"), reason="UMAMI_URL not set")
@pytest.mark.asyncio
async def test_umami_roundtrip():
    from picard.adapters.umami_event_adapter import UmamiEventAdapter
    adapter = UmamiEventAdapter(
        os.environ["UMAMI_URL"],
        os.environ.get("UMAMI_API_KEY", ""),
        os.environ["UMAMI_WEBSITE_ID"],
    )
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Google Analytics 4
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("GA4_API_SECRET"), reason="GA4_API_SECRET not set")
@pytest.mark.asyncio
async def test_ga4_write():
    from picard.adapters.google_analytics_adapter import GoogleAnalytics4Adapter
    adapter = GoogleAnalytics4Adapter(
        os.environ["GA4_API_SECRET"],
        os.environ["GA4_MEASUREMENT_ID"],
    )
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVz")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVz"
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Stripe
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("STRIPE_API_KEY"), reason="STRIPE_API_KEY not set")
@pytest.mark.asyncio
async def test_stripe_roundtrip():
    from picard.adapters.stripe_metadata_adapter import StripeMetadataAdapter
    adapter = StripeMetadataAdapter(os.environ["STRIPE_API_KEY"])
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


@pytest.mark.skipif(not os.getenv("STRIPE_API_KEY"), reason="STRIPE_API_KEY not set")
@pytest.mark.asyncio
async def test_stripe_health():
    from picard.adapters.stripe_metadata_adapter import StripeMetadataAdapter
    adapter = StripeMetadataAdapter(os.environ["STRIPE_API_KEY"])
    assert await adapter.health_check()


# ---------------------------------------------------------------------------
# WooCommerce
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("WC_CONSUMER_KEY"), reason="WC_CONSUMER_KEY not set")
@pytest.mark.asyncio
async def test_woocommerce_roundtrip():
    from picard.adapters.woocommerce_meta_adapter import WoocommerceMetaAdapter
    adapter = WoocommerceMetaAdapter(
        os.environ["WC_URL"],
        os.environ["WC_CONSUMER_KEY"],
        os.environ["WC_CONSUMER_SECRET"],
    )
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Magento
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("MAGENTO_BASE_URL"), reason="MAGENTO_BASE_URL not set")
@pytest.mark.asyncio
async def test_magento_roundtrip():
    from picard.adapters.magento_attribute_adapter import MagentoAttributeAdapter
    adapter = MagentoAttributeAdapter(os.environ["MAGENTO_BASE_URL"], os.environ["MAGENTO_ADMIN_TOKEN"])
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Paddle
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("PADDLE_API_KEY"), reason="PADDLE_API_KEY not set")
@pytest.mark.asyncio
async def test_paddle_roundtrip():
    from picard.adapters.paddle_metadata_adapter import PaddleMetadataAdapter
    adapter = PaddleMetadataAdapter(os.environ["PADDLE_API_KEY"])
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Square
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("SQUARE_ACCESS_TOKEN"), reason="SQUARE_ACCESS_TOKEN not set")
@pytest.mark.asyncio
async def test_square_roundtrip():
    from picard.adapters.square_catalog_adapter import SquareCatalogAdapter
    adapter = SquareCatalogAdapter(os.environ["SQUARE_ACCESS_TOKEN"])
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# NocoDB
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("NOCODB_API_URL"), reason="NOCODB_API_URL not set")
@pytest.mark.asyncio
async def test_nocodb_roundtrip():
    from picard.adapters.nocodb_row_adapter import NocodbRowAdapter
    adapter = NocodbRowAdapter(
        os.environ["NOCODB_API_URL"],
        os.environ["NOCODB_API_TOKEN"],
        os.environ["NOCODB_TABLE_ID"],
    )
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Baserow
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("BASEROW_API_URL"), reason="BASEROW_API_URL not set")
@pytest.mark.asyncio
async def test_baserow_roundtrip():
    from picard.adapters.baserow_row_adapter import BaserowRowAdapter
    adapter = BaserowRowAdapter(
        os.environ["BASEROW_API_URL"],
        os.environ["BASEROW_API_TOKEN"],
        os.environ["BASEROW_TABLE_ID"],
    )
    ref = await adapter.write_chunk("PCHK:2:mani:0:0:1:dGVzdA")
    chunk = await adapter.read_chunk(ref)
    assert chunk == "PCHK:2:mani:0:0:1:dGVzdA"
    await adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Adapter registration smoke tests (no creds needed)
# ---------------------------------------------------------------------------

def test_adapters_importable():
    from picard.adapters.posthog_event_adapter import PosthogEventAdapter
    from picard.adapters.heap_event_adapter import HeapEventAdapter
    from picard.adapters.plausible_event_adapter import PlausibleEventAdapter
    from picard.adapters.umami_event_adapter import UmamiEventAdapter
    from picard.adapters.google_analytics_adapter import GoogleAnalytics4Adapter
    from picard.adapters.stripe_metadata_adapter import StripeMetadataAdapter
    from picard.adapters.woocommerce_meta_adapter import WoocommerceMetaAdapter
    from picard.adapters.magento_attribute_adapter import MagentoAttributeAdapter
    from picard.adapters.paddle_metadata_adapter import PaddleMetadataAdapter
    from picard.adapters.square_catalog_adapter import SquareCatalogAdapter
    from picard.adapters.nocodb_row_adapter import NocodbRowAdapter
    from picard.adapters.baserow_row_adapter import BaserowRowAdapter
    assert PosthogEventAdapter
    assert HeapEventAdapter
    assert PlausibleEventAdapter
    assert UmamiEventAdapter
    assert GoogleAnalytics4Adapter
    assert StripeMetadataAdapter
    assert WoocommerceMetaAdapter
    assert MagentoAttributeAdapter
    assert PaddleMetadataAdapter
    assert SquareCatalogAdapter
    assert NocodbRowAdapter
    assert BaserowRowAdapter


def test_adapter_profiles():
    from picard.adapters.posthog_event_adapter import PosthogEventAdapter
    from picard.adapters.stripe_metadata_adapter import StripeMetadataAdapter
    from picard.adapters.nocodb_row_adapter import NocodbRowAdapter
    p1 = PosthogEventAdapter("key").profile()
    assert p1.name == "posthog-event"
    assert p1.persistent is True
    p2 = StripeMetadataAdapter("sk_test_x").profile()
    assert p2.name == "stripe-metadata"
    p3 = NocodbRowAdapter("http://x", "tok", "tbl").profile()
    assert p3.name == "nocodb-row"
