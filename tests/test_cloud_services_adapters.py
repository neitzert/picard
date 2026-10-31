"""Tests for cloud platform service adapters (wave 3)."""
from __future__ import annotations

import os
import pytest
import asyncio

CHUNK = "PCHK:2:test-manifest-cloud:0:0:1:dGVzdC1jaHVuay1jbG91ZA=="
MID = "test-manifest-cloud"


# ---------------------------------------------------------------------------
# aws-ssm-param
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("AWS_ACCESS_KEY_ID"),
                    reason="AWS_ACCESS_KEY_ID not set")
def test_aws_ssm_param_roundtrip():
    from picard.adapters.aws_ssm_param_adapter import AwsSsmParamAdapter
    adapter = AwsSsmParamAdapter(region=os.getenv("AWS_DEFAULT_REGION", "us-east-1"))
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name == "aws-ssm-param"
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


@pytest.mark.skipif(not os.getenv("AWS_ACCESS_KEY_ID"),
                    reason="AWS_ACCESS_KEY_ID not set")
def test_aws_ssm_param_list():
    from picard.adapters.aws_ssm_param_adapter import AwsSsmParamAdapter
    adapter = AwsSsmParamAdapter(region=os.getenv("AWS_DEFAULT_REGION", "us-east-1"))
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    refs = asyncio.run(adapter.list_chunks(MID))
    assert any(r.location == ref.location for r in refs)
    asyncio.run(adapter.delete_chunk(ref))


def test_aws_ssm_param_health_no_creds():
    from picard.adapters.aws_ssm_param_adapter import AwsSsmParamAdapter
    adapter = AwsSsmParamAdapter()
    # Without credentials, boto3 will fail but health_check catches it
    result = asyncio.run(adapter.health_check())
    assert isinstance(result, bool)


def test_aws_ssm_param_profile():
    from picard.adapters.aws_ssm_param_adapter import AwsSsmParamAdapter
    p = AwsSsmParamAdapter().profile()
    assert p.name == "aws-ssm-param"
    assert p.persistent is True


# ---------------------------------------------------------------------------
# vercel-edge-config
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("VERCEL_ACCESS_TOKEN"),
                    reason="VERCEL_ACCESS_TOKEN not set")
def test_vercel_edge_config_roundtrip():
    from picard.adapters.vercel_edge_config_adapter import VercelEdgeConfigAdapter
    adapter = VercelEdgeConfigAdapter(
        access_token=os.getenv("VERCEL_ACCESS_TOKEN", ""),
        edge_config_id=os.getenv("VERCEL_EDGE_CONFIG_ID", ""),
    )
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name == "vercel-edge-config"
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))
    asyncio.run(adapter.close())


def test_vercel_edge_config_inprocess_roundtrip():
    from picard.adapters.vercel_edge_config_adapter import VercelEdgeConfigAdapter
    adapter = VercelEdgeConfigAdapter()
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name == "vercel-edge-config"
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    deleted = asyncio.run(adapter.delete_chunk(ref))
    assert deleted is True


def test_vercel_edge_config_list_inprocess():
    from picard.adapters.vercel_edge_config_adapter import VercelEdgeConfigAdapter
    adapter = VercelEdgeConfigAdapter()
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    refs = asyncio.run(adapter.list_chunks(MID))
    assert len(refs) >= 1
    asyncio.run(adapter.delete_chunk(ref))


def test_vercel_edge_config_profile():
    from picard.adapters.vercel_edge_config_adapter import VercelEdgeConfigAdapter
    p = VercelEdgeConfigAdapter().profile()
    assert p.name == "vercel-edge-config"
    assert p.persistent is True


# ---------------------------------------------------------------------------
# azure-table-storage
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("AZURE_STORAGE_CONNECTION_STRING"),
                    reason="AZURE_STORAGE_CONNECTION_STRING not set")
def test_azure_table_storage_roundtrip():
    from picard.adapters.azure_table_storage_adapter import AzureTableStorageAdapter
    adapter = AzureTableStorageAdapter(
        connection_string=os.getenv("AZURE_STORAGE_CONNECTION_STRING", ""))
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name == "azure-table-storage"
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


def test_azure_table_storage_inprocess_roundtrip():
    from picard.adapters.azure_table_storage_adapter import AzureTableStorageAdapter
    adapter = AzureTableStorageAdapter()
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


def test_azure_table_storage_profile():
    from picard.adapters.azure_table_storage_adapter import AzureTableStorageAdapter
    p = AzureTableStorageAdapter().profile()
    assert p.name == "azure-table-storage"
    assert p.persistent is True


# ---------------------------------------------------------------------------
# azure-service-bus
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("AZURE_SERVICE_BUS_CONNECTION_STRING"),
                    reason="AZURE_SERVICE_BUS_CONNECTION_STRING not set")
def test_azure_service_bus_roundtrip():
    from picard.adapters.azure_service_bus_adapter import AzureServiceBusAdapter
    adapter = AzureServiceBusAdapter(
        connection_string=os.getenv("AZURE_SERVICE_BUS_CONNECTION_STRING", ""))
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name == "azure-service-bus"
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK


def test_azure_service_bus_inprocess_roundtrip():
    from picard.adapters.azure_service_bus_adapter import AzureServiceBusAdapter
    adapter = AzureServiceBusAdapter()
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


def test_azure_service_bus_profile():
    from picard.adapters.azure_service_bus_adapter import AzureServiceBusAdapter
    p = AzureServiceBusAdapter().profile()
    assert p.name == "azure-service-bus"
    assert p.persistent is True


# ---------------------------------------------------------------------------
# gcp-firestore
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"),
                    reason="GOOGLE_APPLICATION_CREDENTIALS not set")
def test_gcp_firestore_roundtrip():
    from picard.adapters.gcp_firestore_adapter import GcpFirestoreAdapter
    adapter = GcpFirestoreAdapter(project=os.getenv("GCP_PROJECT_ID", ""))
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name == "gcp-firestore"
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))
    asyncio.run(adapter.close())


def test_gcp_firestore_inprocess_roundtrip():
    from picard.adapters.gcp_firestore_adapter import GcpFirestoreAdapter
    adapter = GcpFirestoreAdapter()
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


def test_gcp_firestore_profile():
    from picard.adapters.gcp_firestore_adapter import GcpFirestoreAdapter
    p = GcpFirestoreAdapter().profile()
    assert p.name == "gcp-firestore"
    assert p.persistent is True


# ---------------------------------------------------------------------------
# gcp-spanner
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"),
                    reason="GOOGLE_APPLICATION_CREDENTIALS not set")
def test_gcp_spanner_roundtrip():
    from picard.adapters.gcp_spanner_adapter import GcpSpannerAdapter
    adapter = GcpSpannerAdapter(
        project=os.getenv("GCP_PROJECT_ID", ""),
        instance_id=os.getenv("GCP_SPANNER_INSTANCE", "picard"),
        database_id=os.getenv("GCP_SPANNER_DATABASE", "picard"),
    )
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name == "gcp-spanner"
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


def test_gcp_spanner_inprocess_roundtrip():
    from picard.adapters.gcp_spanner_adapter import GcpSpannerAdapter
    adapter = GcpSpannerAdapter()
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


def test_gcp_spanner_profile():
    from picard.adapters.gcp_spanner_adapter import GcpSpannerAdapter
    p = GcpSpannerAdapter().profile()
    assert p.name == "gcp-spanner"
    assert p.persistent is True


# ---------------------------------------------------------------------------
# do-spaces
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("DO_SPACES_KEY"),
                    reason="DO_SPACES_KEY not set")
def test_do_spaces_roundtrip():
    from picard.adapters.digitalocean_spaces_adapter import DigitalOceanSpacesAdapter
    adapter = DigitalOceanSpacesAdapter(
        region=os.getenv("DO_SPACES_REGION", "nyc3"),
        access_key=os.getenv("DO_SPACES_KEY", ""),
        secret_key=os.getenv("DO_SPACES_SECRET", ""),
        bucket=os.getenv("DO_SPACES_BUCKET", "picard-test"),
    )
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name == "do-spaces"
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


def test_do_spaces_inprocess_roundtrip():
    from picard.adapters.digitalocean_spaces_adapter import DigitalOceanSpacesAdapter
    adapter = DigitalOceanSpacesAdapter()
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


def test_do_spaces_profile():
    from picard.adapters.digitalocean_spaces_adapter import DigitalOceanSpacesAdapter
    p = DigitalOceanSpacesAdapter().profile()
    assert p.name == "do-spaces"
    assert p.persistent is True


# ---------------------------------------------------------------------------
# bunny-storage
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("BUNNY_API_KEY"),
                    reason="BUNNY_API_KEY not set")
def test_bunny_storage_roundtrip():
    from picard.adapters.bunny_storage_adapter import BunnyStorageAdapter
    adapter = BunnyStorageAdapter(
        api_key=os.getenv("BUNNY_API_KEY", ""),
        storage_zone=os.getenv("BUNNY_STORAGE_ZONE", "picard"),
        region=os.getenv("BUNNY_REGION", "de"),
    )
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name == "bunny-storage"
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))
    asyncio.run(adapter.close())


def test_bunny_storage_inprocess_roundtrip():
    from picard.adapters.bunny_storage_adapter import BunnyStorageAdapter
    adapter = BunnyStorageAdapter()
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    got = asyncio.run(adapter.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(adapter.delete_chunk(ref))


def test_bunny_storage_list_inprocess():
    from picard.adapters.bunny_storage_adapter import BunnyStorageAdapter
    adapter = BunnyStorageAdapter()
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    refs = asyncio.run(adapter.list_chunks(MID))
    assert len(refs) >= 1
    asyncio.run(adapter.delete_chunk(ref))


def test_bunny_storage_profile():
    from picard.adapters.bunny_storage_adapter import BunnyStorageAdapter
    p = BunnyStorageAdapter().profile()
    assert p.name == "bunny-storage"
    assert p.persistent is True
