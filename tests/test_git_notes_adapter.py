import os
import subprocess
import tempfile
import pytest

from picard.adapters.git_notes_adapter import GitNotesAdapter


@pytest.fixture
def git_repo(tmp_path):
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.email", "test@test.com"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.name",  "Test"], check=True, capture_output=True)
    (tmp_path / "init.txt").write_text("init")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "init"], check=True, capture_output=True)
    return tmp_path


@pytest.mark.asyncio
async def test_write_read_delete(git_repo):
    a = GitNotesAdapter(repo_path=str(git_repo))
    ref = await a.write_chunk("hello-git-notes")
    assert ref.adapter_name == "git-notes"
    data = await a.read_chunk(ref)
    assert data == "hello-git-notes"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks(git_repo):
    a = GitNotesAdapter(repo_path=str(git_repo))
    ref = await a.write_chunk("manifest-git-1-chunk")
    refs = await a.list_chunks("manifest-git-1")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check(git_repo):
    a = GitNotesAdapter(repo_path=str(git_repo))
    assert await a.health_check() is True
