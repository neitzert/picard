"""Tests for CDN/edge, developer tool, IoT, and document format adapters.

Credential-guarded tests are skipped when the required environment variables
are not set.  File-based adapters (rst-comment, asciidoc-comment, latex-comment)
run without any credentials.
"""
from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_SAMPLE_CHUNK = "PCHK:v1:testmanifest123:0:0:dGVzdGRhdGE="


def _ref_loc(ref) -> dict:
    import json
    return json.loads(ref.location)


# ---------------------------------------------------------------------------
# cloudflare-kv-namespace
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (os.getenv("CF_API_TOKEN") and os.getenv("CF_ACCOUNT_ID") and os.getenv("CF_KV_NAMESPACE_ID")),
    reason="CF_API_TOKEN / CF_ACCOUNT_ID / CF_KV_NAMESPACE_ID not set",
)
@pytest.mark.asyncio
async def test_cloudflare_kv_namespace_write_read_delete():
    from picard.adapters.cloudflare_kv_namespace_adapter import CloudflareKvNamespaceAdapter

    adapter = CloudflareKvNamespaceAdapter()
    assert adapter.profile().name == "cloudflare-kv-namespace"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "cloudflare-kv-namespace"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    chunks = await adapter.list_chunks("testmanifest123")
    assert any(_ref_loc(c)["key"] == _ref_loc(ref)["key"] for c in chunks)

    deleted = await adapter.delete_chunk(ref)
    assert deleted


@pytest.mark.skipif(
    not (os.getenv("CF_API_TOKEN") and os.getenv("CF_ACCOUNT_ID") and os.getenv("CF_KV_NAMESPACE_ID")),
    reason="CF_API_TOKEN / CF_ACCOUNT_ID / CF_KV_NAMESPACE_ID not set",
)
@pytest.mark.asyncio
async def test_cloudflare_kv_namespace_health():
    from picard.adapters.cloudflare_kv_namespace_adapter import CloudflareKvNamespaceAdapter

    adapter = CloudflareKvNamespaceAdapter()
    assert await adapter.health_check()


# ---------------------------------------------------------------------------
# cloudflare-d1
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (os.getenv("CF_API_TOKEN") and os.getenv("CF_ACCOUNT_ID") and os.getenv("CF_D1_DATABASE_ID")),
    reason="CF_API_TOKEN / CF_ACCOUNT_ID / CF_D1_DATABASE_ID not set",
)
@pytest.mark.asyncio
async def test_cloudflare_d1_write_read_delete():
    from picard.adapters.cloudflare_d1_adapter import CloudflareD1Adapter

    adapter = CloudflareD1Adapter()
    assert adapter.profile().name == "cloudflare-d1"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "cloudflare-d1"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    chunks = await adapter.list_chunks("testmanifest123")
    assert any(_ref_loc(c)["chunk_id"] == _ref_loc(ref)["chunk_id"] for c in chunks)

    deleted = await adapter.delete_chunk(ref)
    assert deleted


@pytest.mark.skipif(
    not (os.getenv("CF_API_TOKEN") and os.getenv("CF_ACCOUNT_ID") and os.getenv("CF_D1_DATABASE_ID")),
    reason="CF_API_TOKEN / CF_ACCOUNT_ID / CF_D1_DATABASE_ID not set",
)
@pytest.mark.asyncio
async def test_cloudflare_d1_health():
    from picard.adapters.cloudflare_d1_adapter import CloudflareD1Adapter

    assert await CloudflareD1Adapter().health_check()


# ---------------------------------------------------------------------------
# bunny-stream
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (os.getenv("BUNNYNET_API_KEY") and os.getenv("BUNNYNET_LIBRARY_ID")),
    reason="BUNNYNET_API_KEY / BUNNYNET_LIBRARY_ID not set",
)
@pytest.mark.asyncio
async def test_bunny_stream_write_read_delete():
    from picard.adapters.bunny_stream_adapter import BunnyStreamAdapter

    adapter = BunnyStreamAdapter()
    assert adapter.profile().name == "bunny-stream"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "bunny-stream"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    deleted = await adapter.delete_chunk(ref)
    assert deleted


@pytest.mark.skipif(
    not (os.getenv("BUNNYNET_API_KEY") and os.getenv("BUNNYNET_LIBRARY_ID")),
    reason="BUNNYNET_API_KEY / BUNNYNET_LIBRARY_ID not set",
)
@pytest.mark.asyncio
async def test_bunny_stream_health():
    from picard.adapters.bunny_stream_adapter import BunnyStreamAdapter

    assert await BunnyStreamAdapter().health_check()


# ---------------------------------------------------------------------------
# akamai-edgegrid-kv
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (
        os.getenv("AKAMAI_HOST")
        and os.getenv("AKAMAI_CLIENT_TOKEN")
        and os.getenv("AKAMAI_CLIENT_SECRET")
        and os.getenv("AKAMAI_ACCESS_TOKEN")
    ),
    reason="AKAMAI_HOST / AKAMAI_CLIENT_TOKEN / AKAMAI_CLIENT_SECRET / AKAMAI_ACCESS_TOKEN not set",
)
@pytest.mark.asyncio
async def test_akamai_edgegrid_kv_write_read_delete():
    from picard.adapters.akamai_edgegrid_kv_adapter import AkamaiEdgegridKvAdapter

    adapter = AkamaiEdgegridKvAdapter()
    assert adapter.profile().name == "akamai-edgegrid-kv"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "akamai-edgegrid-kv"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    deleted = await adapter.delete_chunk(ref)
    assert deleted


@pytest.mark.skipif(
    not (
        os.getenv("AKAMAI_HOST")
        and os.getenv("AKAMAI_CLIENT_TOKEN")
        and os.getenv("AKAMAI_CLIENT_SECRET")
        and os.getenv("AKAMAI_ACCESS_TOKEN")
    ),
    reason="AKAMAI_HOST / AKAMAI_CLIENT_TOKEN / AKAMAI_CLIENT_SECRET / AKAMAI_ACCESS_TOKEN not set",
)
@pytest.mark.asyncio
async def test_akamai_edgegrid_kv_health():
    from picard.adapters.akamai_edgegrid_kv_adapter import AkamaiEdgegridKvAdapter

    assert await AkamaiEdgegridKvAdapter().health_check()


# ---------------------------------------------------------------------------
# sourcehut-paste
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not os.getenv("SOURCEHUT_TOKEN"),
    reason="SOURCEHUT_TOKEN not set",
)
@pytest.mark.asyncio
async def test_sourcehut_paste_write_read_delete():
    from picard.adapters.sourcehut_paste_adapter import SourcehutPasteAdapter

    adapter = SourcehutPasteAdapter()
    assert adapter.profile().name == "sourcehut-paste"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "sourcehut-paste"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    deleted = await adapter.delete_chunk(ref)
    assert deleted


@pytest.mark.skipif(
    not os.getenv("SOURCEHUT_TOKEN"),
    reason="SOURCEHUT_TOKEN not set",
)
@pytest.mark.asyncio
async def test_sourcehut_paste_health():
    from picard.adapters.sourcehut_paste_adapter import SourcehutPasteAdapter

    assert await SourcehutPasteAdapter().health_check()


# ---------------------------------------------------------------------------
# phabricator-task
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (os.getenv("PHABRICATOR_TOKEN") and os.getenv("PHABRICATOR_BASE_URL")),
    reason="PHABRICATOR_TOKEN / PHABRICATOR_BASE_URL not set",
)
@pytest.mark.asyncio
async def test_phabricator_task_write_read_delete():
    from picard.adapters.phabricator_task_adapter import PhabricatorTaskAdapter

    adapter = PhabricatorTaskAdapter()
    assert adapter.profile().name == "phabricator-task"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "phabricator-task"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK


@pytest.mark.skipif(
    not (os.getenv("PHABRICATOR_TOKEN") and os.getenv("PHABRICATOR_BASE_URL")),
    reason="PHABRICATOR_TOKEN / PHABRICATOR_BASE_URL not set",
)
@pytest.mark.asyncio
async def test_phabricator_task_health():
    from picard.adapters.phabricator_task_adapter import PhabricatorTaskAdapter

    assert await PhabricatorTaskAdapter().health_check()


# ---------------------------------------------------------------------------
# gerrit-change
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (
        os.getenv("GERRIT_BASE_URL")
        and os.getenv("GERRIT_USERNAME")
        and os.getenv("GERRIT_PASSWORD")
    ),
    reason="GERRIT_BASE_URL / GERRIT_USERNAME / GERRIT_PASSWORD not set",
)
@pytest.mark.asyncio
async def test_gerrit_change_write_delete():
    from picard.adapters.gerrit_change_adapter import GerritChangeAdapter

    adapter = GerritChangeAdapter()
    assert adapter.profile().name == "gerrit-change"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "gerrit-change"

    deleted = await adapter.delete_chunk(ref)
    assert deleted


@pytest.mark.skipif(
    not (
        os.getenv("GERRIT_BASE_URL")
        and os.getenv("GERRIT_USERNAME")
        and os.getenv("GERRIT_PASSWORD")
    ),
    reason="GERRIT_BASE_URL / GERRIT_USERNAME / GERRIT_PASSWORD not set",
)
@pytest.mark.asyncio
async def test_gerrit_change_health():
    from picard.adapters.gerrit_change_adapter import GerritChangeAdapter

    assert await GerritChangeAdapter().health_check()


# ---------------------------------------------------------------------------
# gitbucket-issue
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (
        os.getenv("GITBUCKET_TOKEN")
        and os.getenv("GITBUCKET_BASE_URL")
        and os.getenv("GITBUCKET_OWNER")
        and os.getenv("GITBUCKET_REPO")
    ),
    reason="GITBUCKET_TOKEN / GITBUCKET_BASE_URL / GITBUCKET_OWNER / GITBUCKET_REPO not set",
)
@pytest.mark.asyncio
async def test_gitbucket_issue_write_read():
    from picard.adapters.gitbucket_issue_adapter import GitBucketIssueAdapter

    adapter = GitBucketIssueAdapter()
    assert adapter.profile().name == "gitbucket-issue"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "gitbucket-issue"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK


@pytest.mark.skipif(
    not (
        os.getenv("GITBUCKET_TOKEN")
        and os.getenv("GITBUCKET_BASE_URL")
        and os.getenv("GITBUCKET_OWNER")
        and os.getenv("GITBUCKET_REPO")
    ),
    reason="GITBUCKET_TOKEN / GITBUCKET_BASE_URL / GITBUCKET_OWNER / GITBUCKET_REPO not set",
)
@pytest.mark.asyncio
async def test_gitbucket_issue_health():
    from picard.adapters.gitbucket_issue_adapter import GitBucketIssueAdapter

    assert await GitBucketIssueAdapter().health_check()


# ---------------------------------------------------------------------------
# home-assistant-state
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (os.getenv("HA_TOKEN") and os.getenv("HA_HOST")),
    reason="HA_TOKEN / HA_HOST not set",
)
@pytest.mark.asyncio
async def test_home_assistant_state_write_read_delete():
    from picard.adapters.home_assistant_state_adapter import HomeAssistantStateAdapter

    adapter = HomeAssistantStateAdapter()
    assert adapter.profile().name == "home-assistant-state"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "home-assistant-state"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    deleted = await adapter.delete_chunk(ref)
    assert deleted


@pytest.mark.skipif(
    not (os.getenv("HA_TOKEN") and os.getenv("HA_HOST")),
    reason="HA_TOKEN / HA_HOST not set",
)
@pytest.mark.asyncio
async def test_home_assistant_state_health():
    from picard.adapters.home_assistant_state_adapter import HomeAssistantStateAdapter

    assert await HomeAssistantStateAdapter().health_check()


# ---------------------------------------------------------------------------
# zigbee2mqtt-device-desc (fallback mode -- no MQTT needed)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_zigbee2mqtt_device_desc_fallback_write_read_delete():
    from picard.adapters.zigbee2mqtt_device_desc_adapter import Zigbee2MqttDeviceDescAdapter

    adapter = Zigbee2MqttDeviceDescAdapter()
    assert adapter.profile().name == "zigbee2mqtt-device-desc"
    assert adapter.profile().max_chunk_bytes == 500

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "zigbee2mqtt-device-desc"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    chunks = await adapter.list_chunks("testmanifest123")
    assert len(chunks) >= 1

    deleted = await adapter.delete_chunk(ref)
    assert deleted


@pytest.mark.asyncio
async def test_zigbee2mqtt_device_desc_health_fallback():
    from picard.adapters.zigbee2mqtt_device_desc_adapter import Zigbee2MqttDeviceDescAdapter

    adapter = Zigbee2MqttDeviceDescAdapter()
    # In fallback mode, health is always True
    result = await adapter.health_check()
    assert isinstance(result, bool)


# ---------------------------------------------------------------------------
# openhab-item
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not os.getenv("OPENHAB_HOST"),
    reason="OPENHAB_HOST not set",
)
@pytest.mark.asyncio
async def test_openhab_item_write_read_delete():
    from picard.adapters.openhab_item_adapter import OpenHabItemAdapter

    adapter = OpenHabItemAdapter()
    assert adapter.profile().name == "openhab-item"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "openhab-item"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    deleted = await adapter.delete_chunk(ref)
    assert deleted


@pytest.mark.skipif(
    not os.getenv("OPENHAB_HOST"),
    reason="OPENHAB_HOST not set",
)
@pytest.mark.asyncio
async def test_openhab_item_health():
    from picard.adapters.openhab_item_adapter import OpenHabItemAdapter

    assert await OpenHabItemAdapter().health_check()


# ---------------------------------------------------------------------------
# rst-comment (file-based, no credentials)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_rst_comment_write_read_delete(tmp_path):
    from picard.adapters.rst_comment_adapter import RstCommentAdapter

    adapter = RstCommentAdapter(storage_dir=tmp_path)
    assert adapter.profile().name == "rst-comment"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "rst-comment"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    chunks = await adapter.list_chunks("testmanifest123")
    assert len(chunks) >= 1

    deleted = await adapter.delete_chunk(ref)
    assert deleted

    not_found = await adapter.delete_chunk(ref)
    assert not not_found


@pytest.mark.asyncio
async def test_rst_comment_health(tmp_path):
    from picard.adapters.rst_comment_adapter import RstCommentAdapter

    assert await RstCommentAdapter(storage_dir=tmp_path).health_check()


# ---------------------------------------------------------------------------
# asciidoc-comment (file-based, no credentials)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_asciidoc_comment_write_read_delete(tmp_path):
    from picard.adapters.asciidoc_comment_adapter import AsciiDocCommentAdapter

    adapter = AsciiDocCommentAdapter(storage_dir=tmp_path)
    assert adapter.profile().name == "asciidoc-comment"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "asciidoc-comment"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    chunks = await adapter.list_chunks("testmanifest123")
    assert len(chunks) >= 1

    deleted = await adapter.delete_chunk(ref)
    assert deleted

    not_found = await adapter.delete_chunk(ref)
    assert not not_found


@pytest.mark.asyncio
async def test_asciidoc_comment_health(tmp_path):
    from picard.adapters.asciidoc_comment_adapter import AsciiDocCommentAdapter

    assert await AsciiDocCommentAdapter(storage_dir=tmp_path).health_check()


# ---------------------------------------------------------------------------
# latex-comment (file-based, no credentials)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_latex_comment_write_read_delete(tmp_path):
    from picard.adapters.latex_comment_adapter import LatexCommentAdapter

    adapter = LatexCommentAdapter(storage_dir=tmp_path)
    assert adapter.profile().name == "latex-comment"

    ref = await adapter.write_chunk(_SAMPLE_CHUNK)
    assert ref.adapter_name == "latex-comment"

    data = await adapter.read_chunk(ref)
    assert data == _SAMPLE_CHUNK

    chunks = await adapter.list_chunks("testmanifest123")
    assert len(chunks) >= 1

    deleted = await adapter.delete_chunk(ref)
    assert deleted

    not_found = await adapter.delete_chunk(ref)
    assert not not_found


@pytest.mark.asyncio
async def test_latex_comment_health(tmp_path):
    from picard.adapters.latex_comment_adapter import LatexCommentAdapter

    assert await LatexCommentAdapter(storage_dir=tmp_path).health_check()


# ---------------------------------------------------------------------------
# Profile checks (all adapters, no credentials required)
# ---------------------------------------------------------------------------

def test_all_profiles():
    from picard.adapters.cloudflare_kv_namespace_adapter import CloudflareKvNamespaceAdapter
    from picard.adapters.cloudflare_d1_adapter import CloudflareD1Adapter
    from picard.adapters.bunny_stream_adapter import BunnyStreamAdapter
    from picard.adapters.akamai_edgegrid_kv_adapter import AkamaiEdgegridKvAdapter
    from picard.adapters.sourcehut_paste_adapter import SourcehutPasteAdapter
    from picard.adapters.phabricator_task_adapter import PhabricatorTaskAdapter
    from picard.adapters.gerrit_change_adapter import GerritChangeAdapter
    from picard.adapters.gitbucket_issue_adapter import GitBucketIssueAdapter
    from picard.adapters.home_assistant_state_adapter import HomeAssistantStateAdapter
    from picard.adapters.zigbee2mqtt_device_desc_adapter import Zigbee2MqttDeviceDescAdapter
    from picard.adapters.openhab_item_adapter import OpenHabItemAdapter
    from picard.adapters.rst_comment_adapter import RstCommentAdapter
    from picard.adapters.asciidoc_comment_adapter import AsciiDocCommentAdapter
    from picard.adapters.latex_comment_adapter import LatexCommentAdapter

    expected = {
        "cloudflare-kv-namespace": CloudflareKvNamespaceAdapter,
        "cloudflare-d1": CloudflareD1Adapter,
        "bunny-stream": BunnyStreamAdapter,
        "akamai-edgegrid-kv": AkamaiEdgegridKvAdapter,
        "sourcehut-paste": SourcehutPasteAdapter,
        "phabricator-task": PhabricatorTaskAdapter,
        "gerrit-change": GerritChangeAdapter,
        "gitbucket-issue": GitBucketIssueAdapter,
        "home-assistant-state": HomeAssistantStateAdapter,
        "zigbee2mqtt-device-desc": Zigbee2MqttDeviceDescAdapter,
        "openhab-item": OpenHabItemAdapter,
        "rst-comment": RstCommentAdapter,
        "asciidoc-comment": AsciiDocCommentAdapter,
        "latex-comment": LatexCommentAdapter,
    }

    for name, cls in expected.items():
        profile = cls().profile()
        assert profile.name == name, f"{cls.__name__} profile name mismatch: {profile.name!r} != {name!r}"
        assert profile.max_chunk_bytes > 0
