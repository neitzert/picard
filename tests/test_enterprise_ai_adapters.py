"""Tests for enterprise SaaS and AI/LLM adapters (0.5.0 batch).

All tests use mocked HTTP sessions -- no live credentials required.
Live integration tests require the corresponding environment variables.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef

CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


def _mock_resp(json_val=None, text_val=None, status=200):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    if json_val is not None:
        resp.json = AsyncMock(return_value=json_val)
    if text_val is not None:
        resp.text = AsyncMock(return_value=text_val)
    resp.__aenter__ = AsyncMock(return_value=resp)
    resp.__aexit__ = AsyncMock(return_value=False)
    return resp


def _mock_session(**kwargs):
    sess = AsyncMock()
    for method, val in kwargs.items():
        resp = _mock_resp(**val) if isinstance(val, dict) else val
        getattr(sess, method).return_value = resp
        setattr(sess, method, MagicMock(return_value=resp))
    return sess


# --- Monday.com ---

class TestMondayItemAdapter:
    def _adapter(self):
        from picard.adapters.monday_item_adapter import MondayItemAdapter
        return MondayItemAdapter(api_key="k", board_id="123")

    def test_profile(self):
        a = self._adapter()
        p = a.profile()
        assert p.name == "monday-item"
        assert p.persistent is True

    @pytest.mark.asyncio
    async def test_write_returns_ref(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"data": {"create_item": {"id": "42"}}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert ref.adapter_name == "monday-item"
        assert "42" in ref.location

    @pytest.mark.asyncio
    async def test_read_from_cache(self):
        a = self._adapter()
        a._reg["tok"] = CHUNK
        ref = StoredChunkRef(adapter_name="monday-item",
                             location=json.dumps({"token": "tok", "item_id": "1", "manifest": "m"}))
        result = await a.read_chunk(ref)
        assert result == CHUNK

    @pytest.mark.asyncio
    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"data": {"me": {"id": "1"}}})
        a._session = _mock_session(post=resp)
        assert await a.health_check() is True

    @pytest.mark.asyncio
    async def test_health_check_no_key(self):
        from picard.adapters.monday_item_adapter import MondayItemAdapter
        a = MondayItemAdapter()
        assert await a.health_check() is False

    @pytest.mark.asyncio
    async def test_delete(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"data": {"delete_item": {"id": "42"}}})
        a._session = _mock_session(post=resp)
        ref = StoredChunkRef(adapter_name="monday-item",
                             location=json.dumps({"token": "tok", "item_id": "42", "manifest": "m"}))
        assert await a.delete_chunk(ref) is True


# --- Wrike ---

class TestWrikeTaskAdapter:
    def _adapter(self):
        from picard.adapters.wrike_task_adapter import WrikeTaskAdapter
        return WrikeTaskAdapter(api_token="tok", folder_id="fld1")

    def test_profile(self):
        assert self._adapter().profile().name == "wrike-task"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"data": [{"id": "IEABC123"}]})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "IEABC123" in ref.location

    @pytest.mark.asyncio
    async def test_read_cache(self):
        a = self._adapter()
        a._reg["t"] = CHUNK
        ref = StoredChunkRef(adapter_name="wrike-task",
                             location=json.dumps({"token": "t", "task_id": "x", "manifest": "m"}))
        assert await a.read_chunk(ref) == CHUNK

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200)
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- Basecamp ---

class TestBasecampMessageAdapter:
    def _adapter(self):
        from picard.adapters.basecamp_message_adapter import BasecampMessageAdapter
        return BasecampMessageAdapter(access_token="t", account_id="123",
                                      project_id="p1", message_board_id="b1")

    def test_profile(self):
        assert self._adapter().profile().name == "basecamp-message"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": 99, "subject": "picard:m:t", "content": CHUNK})
        sess = _mock_session(post=resp)
        sess.closed = False
        a._session = sess
        ref = await a.write_chunk(CHUNK)
        assert "99" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val=[])
        sess = _mock_session(get=resp)
        sess.closed = False
        a._session = sess
        assert await a.health_check() is True


# --- Teamwork ---

class TestTeamworkTaskAdapter:
    def _adapter(self):
        from picard.adapters.teamwork_task_adapter import TeamworkTaskAdapter
        return TeamworkTaskAdapter(api_key="k", site="example", tasklist_id="99")

    def test_profile(self):
        assert self._adapter().profile().name == "teamwork-task"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"todo-item": {"id": 42}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "42" in ref.location


# --- Smartsheet ---

class TestSmartsheetRowAdapter:
    def _adapter(self):
        from picard.adapters.smartsheet_row_adapter import SmartsheetRowAdapter
        return SmartsheetRowAdapter(api_token="t", sheet_id="s1",
                                    name_column_id="c1", data_column_id="c2")

    def test_profile(self):
        assert self._adapter().profile().name == "smartsheet-row"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"result": [{"id": 7777}]})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "7777" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"email": "x"})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- Coda ---

class TestCodaRowAdapter:
    def _adapter(self):
        from picard.adapters.coda_row_adapter import CodaRowAdapter
        return CodaRowAdapter(api_token="t", doc_id="d1", table_id="t1")

    def test_profile(self):
        assert self._adapter().profile().name == "coda-row"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"addedRowIds": ["row-abc"]})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "row-abc" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"name": "me"})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- Height ---

class TestHeightTaskAdapter:
    def _adapter(self):
        from picard.adapters.height_task_adapter import HeightTaskAdapter
        return HeightTaskAdapter(api_key="k", list_id="lst1")

    def test_profile(self):
        assert self._adapter().profile().name == "height-task"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"task": {"id": "task-abc"}, "name": "picard:m:t"})
        sess = _mock_session(post=resp)
        sess.closed = False
        a._session = sess
        ref = await a.write_chunk(CHUNK)
        assert "task-abc" in ref.location


# --- Plane ---

class TestPlaneIssueAdapter:
    def _adapter(self):
        from picard.adapters.plane_issue_adapter import PlaneIssueAdapter
        return PlaneIssueAdapter(api_key="k", workspace_slug="ws", project_id="p1")

    def test_profile(self):
        assert self._adapter().profile().name == "plane-issue"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": "issue-xyz", "name": "picard:m:t"})
        sess = _mock_session(post=resp)
        sess.closed = False
        a._session = sess
        ref = await a.write_chunk(CHUNK)
        assert "issue-xyz" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"id": "me"})
        sess = _mock_session(get=resp)
        sess.closed = False
        a._session = sess
        assert await a.health_check() is True


# --- GitLab Wiki ---

class TestGitlabWikiAdapter:
    def _adapter(self):
        from picard.adapters.gitlab_wiki_adapter import GitlabWikiAdapter
        return GitlabWikiAdapter(api_token="t", project_id="123")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "gitlab-wiki"
        assert p.max_chunk_bytes == 1048576

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"slug": "picard/m/tok1", "content": CHUNK})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "picard/m/tok1" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"id": 1})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- GitHub Release Body ---

class TestGithubReleaseBodyAdapter:
    def _adapter(self):
        from picard.adapters.github_release_body_adapter import GithubReleaseBodyAdapter
        return GithubReleaseBodyAdapter(token="t", owner="owner", repo="repo")

    def test_profile(self):
        assert self._adapter().profile().name == "github-release-body"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": 55, "name": "picard:m:t", "body": CHUNK})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "55" in ref.location


# --- GitHub PR Comment ---

class TestGithubPrCommentAdapter:
    def _adapter(self):
        from picard.adapters.github_pr_comment_adapter import GithubPrCommentAdapter
        return GithubPrCommentAdapter(token="t", owner="owner", repo="repo", pr_number=1)

    def test_profile(self):
        assert self._adapter().profile().name == "github-pr-comment"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": 77, "body": f"<!-- picard:m:t -->\n{CHUNK}"})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "77" in ref.location


# --- Azure DevOps Workitem ---

class TestAzureDevopsWorkitemAdapter:
    def _adapter(self):
        from picard.adapters.azure_devops_workitem_adapter import AzureDevopsWorkitemAdapter
        return AzureDevopsWorkitemAdapter(pat="p", org="org", project="proj")

    def test_profile(self):
        assert self._adapter().profile().name == "azure-devops-workitem"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": 101, "fields": {"System.Title": "picard:m:t"}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "101" in ref.location


# --- Azure DevOps Wiki ---

class TestAzureDevopsWikiAdapter:
    def _adapter(self):
        from picard.adapters.azure_devops_wiki_adapter import AzureDevopsWikiAdapter
        return AzureDevopsWikiAdapter(pat="p", org="org", project="proj", wiki_id="wiki1")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "azure-devops-wiki"
        assert p.max_chunk_bytes == 524288

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"path": "picard/m/t", "content": CHUNK})
        a._session = _mock_session(put=resp)
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["path"].startswith("picard/")


# --- Directus ---

class TestDirectusItemAdapter:
    def _adapter(self):
        from picard.adapters.directus_item_adapter import DirectusItemAdapter
        return DirectusItemAdapter(base_url="http://localhost:8055",
                                   static_token="t", collection="picard_chunks")

    def test_profile(self):
        assert self._adapter().profile().name == "directus-item"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"data": {"id": 5, "picard_name": "picard:m:t",
                                             "picard_data": CHUNK}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "5" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"status": "ok"})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- Strapi ---

class TestStrapiEntryAdapter:
    def _adapter(self):
        from picard.adapters.strapi_entry_adapter import StrapiEntryAdapter
        return StrapiEntryAdapter(base_url="http://localhost:1337", api_token="t")

    def test_profile(self):
        assert self._adapter().profile().name == "strapi-entry"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"data": {"id": 3, "attributes": {"picard_name": "p:m:t",
                                                                      "picard_data": CHUNK}}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "3" in ref.location


# --- Sanity ---

class TestSanityDocumentAdapter:
    def _adapter(self):
        from picard.adapters.sanity_document_adapter import SanityDocumentAdapter
        return SanityDocumentAdapter(api_token="t", project_id="proj1")

    def test_profile(self):
        assert self._adapter().profile().name == "sanity-document"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"transactionId": "tx1", "results": []})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert ref.adapter_name == "sanity-document"
        loc = json.loads(ref.location)
        assert loc["doc_id"].startswith("picard-")


# --- Contentstack ---

class TestContentstackEntryAdapter:
    def _adapter(self):
        from picard.adapters.contentstack_entry_adapter import ContentstackEntryAdapter
        return ContentstackEntryAdapter(api_key="k", authtoken="at", content_type_uid="picard_ct")

    def test_profile(self):
        assert self._adapter().profile().name == "contentstack-entry"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"entry": {"uid": "blt1234", "title": "picard:m:t",
                                              "picard_data": CHUNK}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "blt1234" in ref.location


# --- Storyblok ---

class TestStoryblokStoryAdapter:
    def _adapter(self):
        from picard.adapters.storyblok_story_adapter import StoryblokStoryAdapter
        return StoryblokStoryAdapter(management_token="t", space_id="12345")

    def test_profile(self):
        assert self._adapter().profile().name == "storyblok-story"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"story": {"id": 99, "name": "picard:m:t",
                                              "content": {"data": CHUNK}}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "99" in ref.location


# --- Prismic ---

class TestPrismicDocumentAdapter:
    def _adapter(self):
        from picard.adapters.prismic_document_adapter import PrismicDocumentAdapter
        return PrismicDocumentAdapter(migration_token="mt", repo="myrepo", access_token="at")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "prismic-document"
        assert "experimental" in p.tags


# --- Render ---

class TestRenderEnvSecretAdapter:
    def _adapter(self):
        from picard.adapters.render_env_secret_adapter import RenderEnvSecretAdapter
        return RenderEnvSecretAdapter(api_key="k", service_id="srv1")

    def test_profile(self):
        assert self._adapter().profile().name == "render-env-secret"
        assert self._adapter().profile().max_chunk_bytes == 8192

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val=[])
        a._session = _mock_session(put=resp)
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["env_key"].startswith("PICARD_")

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"id": "srv1"})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- Fly ---

class TestFlySecretAdapter:
    def _adapter(self):
        from picard.adapters.fly_secret_adapter import FlySecretAdapter
        return FlySecretAdapter(api_token="t", app_name="myapp")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "fly-secret"
        assert p.persistent is False

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["key"].startswith("PICARD_")

    @pytest.mark.asyncio
    async def test_read_cold_raises(self):
        a = self._adapter()
        ref = StoredChunkRef(adapter_name="fly-secret",
                             location=json.dumps({"token": "notcached", "key": "PICARD_X",
                                                  "manifest": "m"}))
        a._session = AsyncMock()
        with pytest.raises(RuntimeError, match="write-only"):
            await a.read_chunk(ref)


# --- Vercel ---

class TestVercelEnvVarAdapter:
    def _adapter(self):
        from picard.adapters.vercel_env_var_adapter import VercelEnvVarAdapter
        return VercelEnvVarAdapter(api_token="t", project_id="prj1")

    def test_profile(self):
        assert self._adapter().profile().name == "vercel-env-var"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": "env-abc", "key": "PICARD_T", "value": CHUNK})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "env-abc" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"id": "user1"})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- Railway ---

class TestRailwayVariableAdapter:
    def _adapter(self):
        from picard.adapters.railway_variable_adapter import RailwayVariableAdapter
        return RailwayVariableAdapter(api_token="t", project_id="p", environment_id="e",
                                      service_id="s")

    def test_profile(self):
        assert self._adapter().profile().name == "railway-variable"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"data": {"variableUpsert": True}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["var_name"].startswith("PICARD_")

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"data": {"me": {"id": "u1"}}})
        a._session = _mock_session(post=resp)
        assert await a.health_check() is True


# --- Figma ---

class TestFigmaCommentAdapter:
    def _adapter(self):
        from picard.adapters.figma_comment_adapter import FigmaCommentAdapter
        return FigmaCommentAdapter(api_token="t", file_key="fk1")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "figma-comment"
        assert p.max_chunk_bytes == 1800

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": "c123", "message": "picard:m:t data"})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "c123" in ref.location


# --- Miro ---

class TestMiroStickyNoteAdapter:
    def _adapter(self):
        from picard.adapters.miro_sticky_note_adapter import MiroStickyNoteAdapter
        return MiroStickyNoteAdapter(oauth_token="t", board_id="b1")

    def test_profile(self):
        assert self._adapter().profile().name == "miro-sticky-note"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": "sticky-abc", "data": {"content": "picard:m:t\ndata"}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "sticky-abc" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"id": "b1"})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- Ollama ---

class TestOllamaSystemPromptAdapter:
    def _adapter(self):
        from picard.adapters.ollama_system_prompt_adapter import OllamaSystemPromptAdapter
        return OllamaSystemPromptAdapter()

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "ollama-system-prompt"
        assert p.persistent is False

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"status": "success"})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["model_name"].startswith("picard-")

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"models": []})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True

    @pytest.mark.asyncio
    async def test_health_fail(self):
        a = self._adapter()
        import aiohttp
        sess = AsyncMock()
        sess.get = MagicMock(side_effect=Exception("connection refused"))
        a._session = sess
        assert await a.health_check() is False


# --- OpenAI Thread Message ---

class TestOpenaiThreadMessageAdapter:
    def _adapter(self):
        from picard.adapters.openai_thread_message_adapter import OpenaiThreadMessageAdapter
        return OpenaiThreadMessageAdapter(api_key="sk-test")

    def test_profile(self):
        assert self._adapter().profile().name == "openai-thread-message"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        thread_resp = _mock_resp(json_val={"id": "thread-abc"})
        msg_resp = _mock_resp(json_val={"id": "msg-xyz",
                                        "content": [{"type": "text", "text": {"value": f"picard:m:t\n{CHUNK}"}}]})
        sess = AsyncMock()
        call_count = 0
        def post_side_effect(url, **kwargs):
            nonlocal call_count
            call_count += 1
            return thread_resp if call_count == 1 else msg_resp
        sess.post = MagicMock(side_effect=post_side_effect)
        a._session = sess
        ref = await a.write_chunk(CHUNK)
        assert "msg-xyz" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"data": []})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- OpenAI Vector Store File ---

class TestOpenaiVectorStoreFileAdapter:
    def _adapter(self):
        from picard.adapters.openai_vector_store_file_adapter import OpenaiVectorStoreFileAdapter
        return OpenaiVectorStoreFileAdapter(api_key="sk-test")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "openai-vector-store-file"
        assert p.max_chunk_bytes == 524288


# --- HuggingFace Dataset Card ---

class TestHuggingfaceDatasetCardAdapter:
    def _adapter(self):
        from picard.adapters.huggingface_dataset_card_adapter import HuggingfaceDatasetCardAdapter
        return HuggingfaceDatasetCardAdapter(api_token="hf-t", repo_id="user/picard-test")

    def test_profile(self):
        assert self._adapter().profile().name == "huggingface-dataset-card"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"commitOid": "abc"})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["filename"].endswith(".txt")

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"name": "user"})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- HuggingFace Space README ---

class TestHuggingfaceSpaceReadmeAdapter:
    def _adapter(self):
        from picard.adapters.huggingface_space_readme_adapter import HuggingfaceSpaceReadmeAdapter
        return HuggingfaceSpaceReadmeAdapter(api_token="hf-t", repo_id="user/picard-space")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "huggingface-space-readme"
        assert p.rate_limit_per_min == 10

    @pytest.mark.asyncio
    async def test_health_no_token(self):
        from picard.adapters.huggingface_space_readme_adapter import HuggingfaceSpaceReadmeAdapter
        a = HuggingfaceSpaceReadmeAdapter()
        assert await a.health_check() is False


# --- Langfuse ---

class TestLangfuseObservationAdapter:
    def _adapter(self):
        from picard.adapters.langfuse_observation_adapter import LangfuseObservationAdapter
        return LangfuseObservationAdapter(public_key="pk", secret_key="sk")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "langfuse-observation"
        assert "append-only-no-delete" in p.tags.get("note", "")

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"successes": [], "errors": []})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert ref.adapter_name == "langfuse-observation"

    @pytest.mark.asyncio
    async def test_delete_noop(self):
        a = self._adapter()
        ref = StoredChunkRef(adapter_name="langfuse-observation",
                             location=json.dumps({"token": "t", "span_id": "t", "manifest": "m"}))
        result = await a.delete_chunk(ref)
        assert result is False

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={"status": "ok"})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- Label Studio ---

class TestLabelStudioAnnotationAdapter:
    def _adapter(self):
        from picard.adapters.label_studio_annotation_adapter import LabelStudioAnnotationAdapter
        return LabelStudioAnnotationAdapter(api_token="t", base_url="http://localhost:8080",
                                            project_id=1)

    def test_profile(self):
        assert self._adapter().profile().name == "label-studio-annotation"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": 11, "data": {"picard_name": "picard:m:t",
                                                       "picard_data": CHUNK}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "11" in ref.location

    @pytest.mark.asyncio
    async def test_health_ok(self):
        a = self._adapter()
        resp = _mock_resp(status=200, json_val={})
        a._session = _mock_session(get=resp)
        assert await a.health_check() is True


# --- Weave ---

class TestWeaveOpMetaAdapter:
    def _adapter(self):
        from picard.adapters.weave_op_meta_adapter import WeaveOpMetaAdapter
        return WeaveOpMetaAdapter(api_key="k", entity="user", project="proj")

    def test_profile(self):
        assert self._adapter().profile().name == "weave-op-meta"

    @pytest.mark.asyncio
    async def test_health_fail_no_key(self):
        from picard.adapters.weave_op_meta_adapter import WeaveOpMetaAdapter
        a = WeaveOpMetaAdapter()
        assert await a.health_check() is False


# --- Giskard ---

class TestGiskardTestAdapter:
    def _adapter(self):
        from picard.adapters.giskard_test_adapter import GiskardTestAdapter
        return GiskardTestAdapter(api_key="k", base_url="http://localhost:19000",
                                  project_key="proj1")

    def test_profile(self):
        assert self._adapter().profile().name == "giskard-test"

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": "art-1", "picard_name": "picard:m:t",
                                    "picard_data": CHUNK})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "art-1" in ref.location


# --- Replicate ---

class TestReplicatePredictionMetaAdapter:
    def _adapter(self):
        from picard.adapters.replicate_prediction_meta_adapter import ReplicatePredictionMetaAdapter
        return ReplicatePredictionMetaAdapter(api_token="r-t", model_version="abc123")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "replicate-prediction-meta"
        assert p.persistent is False
        assert "experimental" in p.tags

    @pytest.mark.asyncio
    async def test_write(self):
        a = self._adapter()
        resp = _mock_resp(json_val={"id": "pred-abc", "input": {"picard_data": CHUNK}})
        a._session = _mock_session(post=resp)
        ref = await a.write_chunk(CHUNK)
        assert "pred-abc" in ref.location
