"""Tests for IoT platform and edge/serverless adapters.

All tests that require live credentials are guarded with pytest.mark.skipif.
Adapters that only need local config (influxdb-1x, timescaledb) are guarded
by service-specific env vars. The influxdb-1x adapter is also tested for health
without credentials.
"""
import os
import pytest

pytestmark = pytest.mark.asyncio


# ---------- AWS IoT Shadow ----------

@pytest.mark.skipif(not os.getenv("AWS_IOT_ENDPOINT"), reason="AWS_IOT_ENDPOINT not set")
async def test_aws_iot_shadow_roundtrip():
    from picard.adapters.aws_iot_shadow_adapter import AwsIotShadowAdapter
    from picard.chunk import Chunk
    adapter = AwsIotShadowAdapter(
        endpoint=os.environ["AWS_IOT_ENDPOINT"],
        thing_name=os.getenv("AWS_IOT_THING", "picard-test"),
    )
    chunk = Chunk.encode("aws-iot-shadow-test", "manifest-iot-1", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-iot-1")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


@pytest.mark.skipif(not os.getenv("AWS_IOT_ENDPOINT"), reason="AWS_IOT_ENDPOINT not set")
async def test_aws_iot_shadow_health():
    from picard.adapters.aws_iot_shadow_adapter import AwsIotShadowAdapter
    adapter = AwsIotShadowAdapter(endpoint=os.environ["AWS_IOT_ENDPOINT"])
    assert await adapter.health_check()


# ---------- Azure IoT Twin ----------

@pytest.mark.skipif(not os.getenv("AZURE_IOT_HUB_NAME"), reason="AZURE_IOT_HUB_NAME not set")
async def test_azure_iot_twin_roundtrip():
    from picard.adapters.azure_iot_twin_adapter import AzureIotTwinAdapter
    from picard.chunk import Chunk
    adapter = AzureIotTwinAdapter(
        hub_name=os.environ["AZURE_IOT_HUB_NAME"],
        device_id=os.getenv("AZURE_IOT_DEVICE_ID", "picard-test"),
        sas_token=os.environ["AZURE_IOT_SAS_TOKEN"],
    )
    chunk = Chunk.encode("azure-iot-twin-test", "manifest-iot-2", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    assert await adapter.delete_chunk(ref)


# ---------- GCP IoT Config ----------

@pytest.mark.skipif(not os.getenv("GCP_IOT_PROJECT_ID"), reason="GCP_IOT_PROJECT_ID not set")
async def test_gcp_iot_config_roundtrip():
    from picard.adapters.gcp_iot_config_adapter import GcpIotConfigAdapter
    from picard.chunk import Chunk
    adapter = GcpIotConfigAdapter(
        project_id=os.environ["GCP_IOT_PROJECT_ID"],
        location=os.getenv("GCP_IOT_LOCATION", "us-central1"),
        registry_id=os.getenv("GCP_IOT_REGISTRY", "picard"),
        device_id=os.getenv("GCP_IOT_DEVICE_ID", "picard-store"),
        service_account_json=os.getenv("GCP_SERVICE_ACCOUNT_JSON", ""),
    )
    chunk = Chunk.encode("gcp-iot-test", "manifest-iot-3", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    assert await adapter.delete_chunk(ref)


# ---------- ThingsBoard ----------

@pytest.mark.skipif(not os.getenv("THINGSBOARD_URL"), reason="THINGSBOARD_URL not set")
async def test_thingsboard_telemetry_roundtrip():
    from picard.adapters.thingsboard_telemetry_adapter import ThingsboardTelemetryAdapter
    from picard.chunk import Chunk
    adapter = ThingsboardTelemetryAdapter(
        url=os.environ["THINGSBOARD_URL"],
        access_token=os.environ["THINGSBOARD_ACCESS_TOKEN"],
    )
    chunk = Chunk.encode("thingsboard-test", "manifest-iot-4", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-iot-4")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


async def test_thingsboard_health_no_creds():
    from picard.adapters.thingsboard_telemetry_adapter import ThingsboardTelemetryAdapter
    adapter = ThingsboardTelemetryAdapter()
    assert not await adapter.health_check()


# ---------- Particle ----------

@pytest.mark.skipif(not os.getenv("PARTICLE_ACCESS_TOKEN"), reason="PARTICLE_ACCESS_TOKEN not set")
async def test_particle_variable_roundtrip():
    from picard.adapters.particle_variable_adapter import ParticleVariableAdapter
    from picard.chunk import Chunk
    adapter = ParticleVariableAdapter(
        access_token=os.environ["PARTICLE_ACCESS_TOKEN"],
        device_id=os.environ["PARTICLE_DEVICE_ID"],
    )
    chunk = Chunk.encode("particle-test", "manifest-iot-5", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    assert await adapter.delete_chunk(ref)


# ---------- Balena ----------

@pytest.mark.skipif(not os.getenv("BALENA_API_TOKEN"), reason="BALENA_API_TOKEN not set")
async def test_balena_env_var_roundtrip():
    from picard.adapters.balena_env_var_adapter import BalenaEnvVarAdapter
    from picard.chunk import Chunk
    adapter = BalenaEnvVarAdapter(
        api_token=os.environ["BALENA_API_TOKEN"],
        fleet_id=int(os.environ["BALENA_FLEET_ID"]),
    )
    chunk = Chunk.encode("balena-test", "manifest-iot-6", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-iot-6")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


# ---------- InfluxDB 1.x ----------

@pytest.mark.skipif(not os.getenv("INFLUXDB_1X_URL"), reason="INFLUXDB_1X_URL not set")
async def test_influxdb_1x_roundtrip():
    from picard.adapters.influxdb_1x_adapter import Influxdb1xAdapter
    from picard.chunk import Chunk
    adapter = Influxdb1xAdapter(
        url=os.environ["INFLUXDB_1X_URL"],
        database=os.getenv("INFLUXDB_1X_DB", "picard_test"),
        user=os.getenv("INFLUXDB_1X_USER", ""),
        password=os.getenv("INFLUXDB_1X_PASS", ""),
    )
    chunk = Chunk.encode("influx1x-test", "manifest-iot-7", 0, 1)
    ref = await adapter.write_chunk(chunk)
    import asyncio
    await asyncio.sleep(1)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-iot-7")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


async def test_influxdb_1x_health_unreachable():
    from picard.adapters.influxdb_1x_adapter import Influxdb1xAdapter
    adapter = Influxdb1xAdapter(url="http://localhost:19999", database="nope")
    assert not await adapter.health_check()


# ---------- TimescaleDB ----------

@pytest.mark.skipif(not os.getenv("TIMESCALE_CONNECTION_STRING"), reason="TIMESCALE_CONNECTION_STRING not set")
async def test_timescaledb_row_roundtrip():
    from picard.adapters.timescaledb_row_adapter import TimescaledbRowAdapter
    from picard.chunk import Chunk
    adapter = TimescaledbRowAdapter(connection_string=os.environ["TIMESCALE_CONNECTION_STRING"])
    chunk = Chunk.encode("timescale-test", "manifest-iot-8", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-iot-8")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)
    await adapter.close()


# ---------- Deno KV ----------

@pytest.mark.skipif(not os.getenv("DENO_KV_TOKEN"), reason="DENO_KV_TOKEN not set")
async def test_deno_kv_roundtrip():
    from picard.adapters.deno_kv_adapter import DenoKvAdapter
    from picard.chunk import Chunk
    adapter = DenoKvAdapter(
        token=os.environ["DENO_KV_TOKEN"],
        database_id=os.environ["DENO_KV_DATABASE_ID"],
    )
    chunk = Chunk.encode("deno-kv-test", "manifest-edge-1", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-edge-1")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


async def test_deno_kv_health_no_creds():
    from picard.adapters.deno_kv_adapter import DenoKvAdapter
    adapter = DenoKvAdapter()
    assert not await adapter.health_check()


# ---------- Fastly KV Store ----------

@pytest.mark.skipif(not os.getenv("FASTLY_API_TOKEN"), reason="FASTLY_API_TOKEN not set")
async def test_fastly_kv_store_roundtrip():
    from picard.adapters.fastly_kv_store_adapter import FastlyKvStoreAdapter
    from picard.chunk import Chunk
    adapter = FastlyKvStoreAdapter(
        api_token=os.environ["FASTLY_API_TOKEN"],
        store_id=os.environ["FASTLY_KV_STORE_ID"],
    )
    chunk = Chunk.encode("fastly-test", "manifest-edge-2", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-edge-2")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


# ---------- Netlify KV ----------

@pytest.mark.skipif(not os.getenv("NETLIFY_TOKEN"), reason="NETLIFY_TOKEN not set")
async def test_netlify_kv_roundtrip():
    from picard.adapters.netlify_kv_adapter import NetlifyKvAdapter
    from picard.chunk import Chunk
    adapter = NetlifyKvAdapter(
        token=os.environ["NETLIFY_TOKEN"],
        site_id=os.environ["NETLIFY_SITE_ID"],
    )
    chunk = Chunk.encode("netlify-test", "manifest-edge-3", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    assert await adapter.delete_chunk(ref)


async def test_netlify_kv_health_no_creds():
    from picard.adapters.netlify_kv_adapter import NetlifyKvAdapter
    adapter = NetlifyKvAdapter()
    assert not await adapter.health_check()


# ---------- Appwrite ----------

@pytest.mark.skipif(not os.getenv("APPWRITE_ENDPOINT"), reason="APPWRITE_ENDPOINT not set")
async def test_appwrite_document_roundtrip():
    from picard.adapters.appwrite_document_adapter import AppwriteDocumentAdapter
    from picard.chunk import Chunk
    adapter = AppwriteDocumentAdapter(
        endpoint=os.environ["APPWRITE_ENDPOINT"],
        project_id=os.environ["APPWRITE_PROJECT_ID"],
        api_key=os.environ["APPWRITE_API_KEY"],
        database_id=os.getenv("APPWRITE_DATABASE_ID", "picard"),
        collection_id=os.getenv("APPWRITE_COLLECTION_ID", "chunks"),
    )
    chunk = Chunk.encode("appwrite-test", "manifest-edge-4", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-edge-4")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


# ---------- Xata ----------

@pytest.mark.skipif(not os.getenv("XATA_API_KEY"), reason="XATA_API_KEY not set")
async def test_xata_record_roundtrip():
    from picard.adapters.xata_record_adapter import XataRecordAdapter
    from picard.chunk import Chunk
    adapter = XataRecordAdapter(
        api_key=os.environ["XATA_API_KEY"],
        workspace_url=os.environ["XATA_WORKSPACE_URL"],
    )
    chunk = Chunk.encode("xata-test", "manifest-edge-5", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-edge-5")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


# ---------- Convex ----------

@pytest.mark.skipif(not os.getenv("CONVEX_DEPLOYMENT_URL"), reason="CONVEX_DEPLOYMENT_URL not set")
async def test_convex_document_roundtrip():
    from picard.adapters.convex_document_adapter import ConvexDocumentAdapter
    from picard.chunk import Chunk
    adapter = ConvexDocumentAdapter(
        deployment_url=os.environ["CONVEX_DEPLOYMENT_URL"],
        admin_key=os.environ["CONVEX_ADMIN_KEY"],
    )
    chunk = Chunk.encode("convex-test", "manifest-edge-6", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-edge-6")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


# ---------- Nhost GraphQL ----------

@pytest.mark.skipif(not os.getenv("NHOST_GRAPHQL_URL"), reason="NHOST_GRAPHQL_URL not set")
async def test_nhost_graphql_roundtrip():
    from picard.adapters.nhost_graphql_adapter import NhostGraphqlAdapter
    from picard.chunk import Chunk
    adapter = NhostGraphqlAdapter(
        graphql_url=os.environ["NHOST_GRAPHQL_URL"],
        admin_secret=os.environ["NHOST_ADMIN_SECRET"],
    )
    chunk = Chunk.encode("nhost-test", "manifest-edge-7", 0, 1)
    ref = await adapter.write_chunk(chunk)
    assert await adapter.read_chunk(ref) == chunk
    refs = await adapter.list_chunks("manifest-edge-7")
    assert any(r.location == ref.location for r in refs)
    assert await adapter.delete_chunk(ref)


async def test_nhost_graphql_health_no_creds():
    from picard.adapters.nhost_graphql_adapter import NhostGraphqlAdapter
    adapter = NhostGraphqlAdapter()
    assert not await adapter.health_check()


# ---------- Profile checks ----------

def test_all_profiles():
    from picard.adapters.aws_iot_shadow_adapter import AwsIotShadowAdapter
    from picard.adapters.azure_iot_twin_adapter import AzureIotTwinAdapter
    from picard.adapters.gcp_iot_config_adapter import GcpIotConfigAdapter
    from picard.adapters.thingsboard_telemetry_adapter import ThingsboardTelemetryAdapter
    from picard.adapters.particle_variable_adapter import ParticleVariableAdapter
    from picard.adapters.balena_env_var_adapter import BalenaEnvVarAdapter
    from picard.adapters.influxdb_1x_adapter import Influxdb1xAdapter
    from picard.adapters.timescaledb_row_adapter import TimescaledbRowAdapter
    from picard.adapters.deno_kv_adapter import DenoKvAdapter
    from picard.adapters.fastly_kv_store_adapter import FastlyKvStoreAdapter
    from picard.adapters.netlify_kv_adapter import NetlifyKvAdapter
    from picard.adapters.appwrite_document_adapter import AppwriteDocumentAdapter
    from picard.adapters.xata_record_adapter import XataRecordAdapter
    from picard.adapters.convex_document_adapter import ConvexDocumentAdapter
    from picard.adapters.nhost_graphql_adapter import NhostGraphqlAdapter

    adapters = [
        AwsIotShadowAdapter(), AzureIotTwinAdapter(), GcpIotConfigAdapter(),
        ThingsboardTelemetryAdapter(), ParticleVariableAdapter(), BalenaEnvVarAdapter(),
        Influxdb1xAdapter(), TimescaledbRowAdapter(), DenoKvAdapter(),
        FastlyKvStoreAdapter(), NetlifyKvAdapter(), AppwriteDocumentAdapter(),
        XataRecordAdapter(), ConvexDocumentAdapter(), NhostGraphqlAdapter(),
    ]
    for a in adapters:
        p = a.profile()
        assert p.name
        assert p.max_chunk_bytes > 0
        assert p.persistent is True
        assert p.ordered is False
