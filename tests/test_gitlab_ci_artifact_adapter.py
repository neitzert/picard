"""Tests for gitlab-ci-artifact adapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("GITLAB_TOKEN"), reason="GITLAB_TOKEN not set"
)


@pytest.fixture
def adapter():
    from picard.adapters.gitlab_ci_artifact_adapter import GitlabCiArtifactAdapter
    return GitlabCiArtifactAdapter(
        private_token=os.environ["GITLAB_TOKEN"],
        project_id=os.getenv("GITLAB_PROJECT_ID", ""),
        gitlab_url=os.getenv("GITLAB_URL", "https://gitlab.com"),
    )


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:test-manifest:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:list-manifest-gitlab:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("list-manifest-gitlab")
    assert any(r.location == ref.location for r in refs)


@pytest.mark.asyncio
async def test_delete(adapter):
    chunk = "PCHK:2:del-manifest-gitlab:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    deleted = await adapter.delete_chunk(ref)
    assert deleted is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert result is True
