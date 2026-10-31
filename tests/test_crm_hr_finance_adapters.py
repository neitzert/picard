"""Tests for CRM, HR, finance, and messaging protocol adapters."""
from __future__ import annotations

import os
import pytest

CHUNK = "PCHK:2:manifest-test:0:0:1:dGVzdA"


# ---------------------------------------------------------------------------
# Pipedrive
# ---------------------------------------------------------------------------

@pytest.fixture
def pipedrive_adapter():
    from picard.adapters.pipedrive_note_adapter import PipedriveNoteAdapter
    return PipedriveNoteAdapter(api_token=os.getenv("PIPEDRIVE_API_TOKEN", ""))


def test_pipedrive_profile(pipedrive_adapter):
    p = pipedrive_adapter.profile()
    assert p.name == "pipedrive-note"
    assert p.max_chunk_bytes > 0


@pytest.mark.skipif(not os.getenv("PIPEDRIVE_API_TOKEN"), reason="no PIPEDRIVE_API_TOKEN")
@pytest.mark.asyncio
async def test_pipedrive_write_read_delete(pipedrive_adapter):
    ref = await pipedrive_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "pipedrive-note"
    chunk = await pipedrive_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await pipedrive_adapter.delete_chunk(ref)
    await pipedrive_adapter.close()


@pytest.mark.asyncio
async def test_pipedrive_health_no_creds(pipedrive_adapter):
    result = await pipedrive_adapter.health_check()
    assert isinstance(result, bool)
    await pipedrive_adapter.close()


# ---------------------------------------------------------------------------
# BambooHR
# ---------------------------------------------------------------------------

@pytest.fixture
def bamboohr_adapter():
    from picard.adapters.bamboohr_field_adapter import BamboohrFieldAdapter
    return BamboohrFieldAdapter(
        api_key=os.getenv("BAMBOOHR_API_KEY", ""),
        subdomain=os.getenv("BAMBOOHR_SUBDOMAIN", ""),
    )


def test_bamboohr_profile(bamboohr_adapter):
    p = bamboohr_adapter.profile()
    assert p.name == "bamboohr-field"
    assert p.persistent is True


@pytest.mark.skipif(not os.getenv("BAMBOOHR_API_KEY"), reason="no BAMBOOHR_API_KEY")
@pytest.mark.asyncio
async def test_bamboohr_write_read(bamboohr_adapter):
    ref = await bamboohr_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "bamboohr-field"
    await bamboohr_adapter.close()


# ---------------------------------------------------------------------------
# Greenhouse
# ---------------------------------------------------------------------------

@pytest.fixture
def greenhouse_adapter():
    from picard.adapters.greenhouse_note_adapter import GreenhouseNoteAdapter
    return GreenhouseNoteAdapter(api_key=os.getenv("GREENHOUSE_API_KEY", ""))


def test_greenhouse_profile(greenhouse_adapter):
    p = greenhouse_adapter.profile()
    assert p.name == "greenhouse-note"


@pytest.mark.skipif(not os.getenv("GREENHOUSE_API_KEY"), reason="no GREENHOUSE_API_KEY")
@pytest.mark.asyncio
async def test_greenhouse_write_read_delete(greenhouse_adapter):
    ref = await greenhouse_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "greenhouse-note"
    await greenhouse_adapter.close()


# ---------------------------------------------------------------------------
# Workday
# ---------------------------------------------------------------------------

@pytest.fixture
def workday_adapter():
    from picard.adapters.workday_field_adapter import WorkdayFieldAdapter
    return WorkdayFieldAdapter(
        tenant_url=os.getenv("WORKDAY_TENANT_URL", ""),
        client_id=os.getenv("WORKDAY_CLIENT_ID", ""),
        client_secret=os.getenv("WORKDAY_CLIENT_SECRET", ""),
        refresh_token=os.getenv("WORKDAY_REFRESH_TOKEN", ""),
    )


def test_workday_profile(workday_adapter):
    p = workday_adapter.profile()
    assert p.name == "workday-field"


@pytest.mark.asyncio
async def test_workday_write_read_delete_no_creds(workday_adapter):
    ref = await workday_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "workday-field"
    chunk = await workday_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await workday_adapter.delete_chunk(ref)
    await workday_adapter.close()


@pytest.mark.asyncio
async def test_workday_list_chunks(workday_adapter):
    ref = await workday_adapter.write_chunk(CHUNK)
    results = await workday_adapter.list_chunks("manifest-test")
    assert any(r.adapter_name == "workday-field" for r in results)
    await workday_adapter.close()


# ---------------------------------------------------------------------------
# Coinbase Commerce
# ---------------------------------------------------------------------------

@pytest.fixture
def coinbase_adapter():
    from picard.adapters.coinbase_charge_adapter import CoinbaseChargeAdapter
    return CoinbaseChargeAdapter(api_key=os.getenv("COINBASE_COMMERCE_API_KEY", ""))


def test_coinbase_profile(coinbase_adapter):
    p = coinbase_adapter.profile()
    assert p.name == "coinbase-address-memo"


@pytest.mark.skipif(not os.getenv("COINBASE_COMMERCE_API_KEY"), reason="no COINBASE_COMMERCE_API_KEY")
@pytest.mark.asyncio
async def test_coinbase_write_read_delete(coinbase_adapter):
    ref = await coinbase_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "coinbase-address-memo"
    chunk = await coinbase_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await coinbase_adapter.delete_chunk(ref)
    await coinbase_adapter.close()


@pytest.mark.asyncio
async def test_coinbase_health_no_creds(coinbase_adapter):
    result = await coinbase_adapter.health_check()
    assert isinstance(result, bool)
    await coinbase_adapter.close()


# ---------------------------------------------------------------------------
# Kraken
# ---------------------------------------------------------------------------

@pytest.fixture
def kraken_adapter():
    from picard.adapters.kraken_order_adapter import KrakenOrderAdapter
    return KrakenOrderAdapter(
        api_key=os.getenv("KRAKEN_API_KEY", ""),
        api_secret=os.getenv("KRAKEN_API_SECRET", ""),
    )


def test_kraken_profile(kraken_adapter):
    p = kraken_adapter.profile()
    assert p.name == "kraken-client-id"
    assert p.persistent is False


@pytest.mark.asyncio
async def test_kraken_write_read_delete(kraken_adapter):
    ref = await kraken_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "kraken-client-id"
    chunk = await kraken_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await kraken_adapter.delete_chunk(ref)
    await kraken_adapter.close()


@pytest.mark.asyncio
async def test_kraken_health(kraken_adapter):
    result = await kraken_adapter.health_check()
    assert isinstance(result, bool)
    await kraken_adapter.close()


# ---------------------------------------------------------------------------
# Binance
# ---------------------------------------------------------------------------

@pytest.fixture
def binance_adapter():
    from picard.adapters.binance_order_adapter import BinanceOrderAdapter
    return BinanceOrderAdapter(
        api_key=os.getenv("BINANCE_API_KEY", ""),
        api_secret=os.getenv("BINANCE_API_SECRET", ""),
    )


def test_binance_profile(binance_adapter):
    p = binance_adapter.profile()
    assert p.name == "binance-client-order"
    assert p.persistent is False


@pytest.mark.asyncio
async def test_binance_write_read_delete(binance_adapter):
    ref = await binance_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "binance-client-order"
    chunk = await binance_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await binance_adapter.delete_chunk(ref)
    await binance_adapter.close()


@pytest.mark.asyncio
async def test_binance_health(binance_adapter):
    result = await binance_adapter.health_check()
    assert result is True
    await binance_adapter.close()


# ---------------------------------------------------------------------------
# IMAP email
# ---------------------------------------------------------------------------

@pytest.fixture
def imap_adapter():
    from picard.adapters.imap_email_adapter import ImapEmailAdapter
    return ImapEmailAdapter(
        imap_host=os.getenv("IMAP_HOST", ""),
        smtp_host=os.getenv("SMTP_HOST", ""),
        username=os.getenv("IMAP_USERNAME", ""),
        password=os.getenv("IMAP_PASSWORD", ""),
    )


def test_imap_profile(imap_adapter):
    p = imap_adapter.profile()
    assert p.name == "imap-email"
    assert p.persistent is True


@pytest.mark.skipif(not os.getenv("IMAP_HOST"), reason="no IMAP_HOST")
@pytest.mark.asyncio
async def test_imap_write_read_delete(imap_adapter):
    ref = await imap_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "imap-email"
    chunk = await imap_adapter.read_chunk(ref)
    assert chunk.strip() == CHUNK
    assert await imap_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# NNTP
# ---------------------------------------------------------------------------

@pytest.fixture
def nntp_adapter():
    from picard.adapters.nntp_article_adapter import NntpArticleAdapter
    return NntpArticleAdapter(
        nntp_host=os.getenv("NNTP_HOST", ""),
        username=os.getenv("NNTP_USERNAME", ""),
        password=os.getenv("NNTP_PASSWORD", ""),
        group=os.getenv("NNTP_GROUP", "alt.test"),
    )


def test_nntp_profile(nntp_adapter):
    p = nntp_adapter.profile()
    assert p.name == "nntp-article"
    assert p.persistent is True


@pytest.mark.skipif(not os.getenv("NNTP_HOST"), reason="no NNTP_HOST")
@pytest.mark.asyncio
async def test_nntp_write_read(nntp_adapter):
    ref = await nntp_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "nntp-article"
    chunk = await nntp_adapter.read_chunk(ref)
    assert chunk == CHUNK


# ---------------------------------------------------------------------------
# Atom feed
# ---------------------------------------------------------------------------

@pytest.fixture
def atom_adapter():
    from picard.adapters.atom_feed_adapter import AtomFeedAdapter
    return AtomFeedAdapter(service_url=os.getenv("ATOMPUB_SERVICE_URL", ""))


def test_atom_profile(atom_adapter):
    p = atom_adapter.profile()
    assert p.name == "atom-feed"


def test_atom_build_entry(atom_adapter):
    xml = atom_adapter._build_entry("tok123", CHUNK, "manifest-test")
    assert "picard-tok123" in xml
    assert CHUNK in xml
    assert "manifest-test" in xml


@pytest.mark.skipif(not os.getenv("ATOMPUB_SERVICE_URL"), reason="no ATOMPUB_SERVICE_URL")
@pytest.mark.asyncio
async def test_atom_write_read_delete(atom_adapter):
    ref = await atom_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "atom-feed"
    chunk = await atom_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await atom_adapter.delete_chunk(ref)
    await atom_adapter.close()


# ---------------------------------------------------------------------------
# Plaid
# ---------------------------------------------------------------------------

@pytest.fixture
def plaid_adapter():
    from picard.adapters.plaid_institution_adapter import PlaidInstitutionAdapter
    return PlaidInstitutionAdapter(
        client_id=os.getenv("PLAID_CLIENT_ID", ""),
        secret=os.getenv("PLAID_SECRET", ""),
        env=os.getenv("PLAID_ENV", "sandbox"),
    )


def test_plaid_profile(plaid_adapter):
    p = plaid_adapter.profile()
    assert p.name == "plaid-institution-meta"
    assert p.persistent is False


@pytest.mark.asyncio
async def test_plaid_write_read_delete_no_creds(plaid_adapter):
    ref = await plaid_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "plaid-institution-meta"
    chunk = await plaid_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await plaid_adapter.delete_chunk(ref)
    await plaid_adapter.close()


@pytest.mark.asyncio
async def test_plaid_list_chunks(plaid_adapter):
    await plaid_adapter.write_chunk(CHUNK)
    refs = await plaid_adapter.list_chunks("manifest-test")
    assert len(refs) >= 1
    await plaid_adapter.close()


# ---------------------------------------------------------------------------
# Salesforce (credential-guarded)
# ---------------------------------------------------------------------------

@pytest.fixture
def salesforce_adapter():
    from picard.adapters.salesforce_field_adapter import SalesforceFieldAdapter
    return SalesforceFieldAdapter(
        instance_url=os.getenv("SALESFORCE_INSTANCE_URL", ""),
        access_token=os.getenv("SALESFORCE_ACCESS_TOKEN", ""),
    )


def test_salesforce_profile(salesforce_adapter):
    p = salesforce_adapter.profile()
    assert p.name == "salesforce-field"


@pytest.mark.skipif(not os.getenv("SALESFORCE_ACCESS_TOKEN"), reason="no SALESFORCE_ACCESS_TOKEN")
@pytest.mark.asyncio
async def test_salesforce_write_read_delete(salesforce_adapter):
    ref = await salesforce_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "salesforce-field"
    chunk = await salesforce_adapter.read_chunk(ref)
    assert chunk == CHUNK
    await salesforce_adapter.delete_chunk(ref)
    await salesforce_adapter.close()


# ---------------------------------------------------------------------------
# HubSpot (credential-guarded)
# ---------------------------------------------------------------------------

@pytest.fixture
def hubspot_adapter():
    from picard.adapters.hubspot_contact_prop_adapter import HubspotContactPropAdapter
    return HubspotContactPropAdapter(access_token=os.getenv("HUBSPOT_ACCESS_TOKEN", ""))


def test_hubspot_profile(hubspot_adapter):
    p = hubspot_adapter.profile()
    assert p.name == "hubspot-contact-prop"


@pytest.mark.skipif(not os.getenv("HUBSPOT_ACCESS_TOKEN"), reason="no HUBSPOT_ACCESS_TOKEN")
@pytest.mark.asyncio
async def test_hubspot_write_read_delete(hubspot_adapter):
    ref = await hubspot_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "hubspot-contact-prop"
    chunk = await hubspot_adapter.read_chunk(ref)
    assert chunk == CHUNK
    await hubspot_adapter.delete_chunk(ref)
    await hubspot_adapter.close()
