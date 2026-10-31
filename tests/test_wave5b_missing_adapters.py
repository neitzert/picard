"""Tests for wave5-b missing adapters."""
import json
import os
import pytest
from unittest.mock import AsyncMock, MagicMock

CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


def _mock_resp(status=200, json_data=None, text_data=None):
    resp = MagicMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    if json_data is not None:
        resp.json = AsyncMock(return_value=json_data)
    if text_data is not None:
        resp.text = AsyncMock(return_value=text_data)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _mock_sess(post=None, get=None, delete=None, put=None):
    s = MagicMock()
    s.closed = False
    if post is not None:
        s.post = MagicMock(return_value=post)
    if get is not None:
        s.get = MagicMock(return_value=get)
    if delete is not None:
        s.delete = MagicMock(return_value=delete)
    if put is not None:
        s.put = MagicMock(return_value=put)
    return s


# --- box-note ---
from picard.adapters.box_note_adapter import BoxNoteAdapter

def test_box_profile():
    p = BoxNoteAdapter().profile()
    assert p.name == "box-note"
    assert p.persistent is True

@pytest.mark.asyncio
async def test_box_write():
    a = BoxNoteAdapter(access_token="tok", parent_folder_id="0")
    a._session = _mock_sess(post=_mock_resp(201, {"id": "f123"}))
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["file_id"] == "f123"


# --- basecamp-message ---
from picard.adapters.basecamp_message_adapter import BasecampMessageAdapter

def test_basecamp_profile():
    p = BasecampMessageAdapter().profile()
    assert p.name == "basecamp-message"

@pytest.mark.asyncio
async def test_basecamp_write():
    a = BasecampMessageAdapter(account_id="1", access_token="tok", project_id="2", message_board_id="3")
    a._session = _mock_sess(post=_mock_resp(201, {"id": 99}))
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["msg_id"] == 99


# --- plane-issue ---
from picard.adapters.plane_issue_adapter import PlaneIssueAdapter

def test_plane_profile():
    p = PlaneIssueAdapter().profile()
    assert p.name == "plane-issue"

@pytest.mark.asyncio
async def test_plane_write():
    a = PlaneIssueAdapter(api_key="k", workspace_slug="ws", project_id="proj")
    a._session = _mock_sess(post=_mock_resp(201, {"id": "issue-abc"}))
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["issue_id"] == "issue-abc"


# --- height-task ---
from picard.adapters.height_task_adapter import HeightTaskAdapter

def test_height_profile():
    p = HeightTaskAdapter().profile()
    assert p.name == "height-task"

@pytest.mark.asyncio
async def test_height_write():
    a = HeightTaskAdapter(api_key="k", list_id="list1")
    a._session = _mock_sess(post=_mock_resp(201, {"task": {"id": "t-xyz"}}))
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["task_id"] == "t-xyz"


# --- zendesk-ticket ---
from picard.adapters.zendesk_ticket_adapter import ZendeskTicketAdapter

def test_zendesk_profile():
    p = ZendeskTicketAdapter().profile()
    assert p.name == "zendesk-ticket"

@pytest.mark.asyncio
async def test_zendesk_write():
    a = ZendeskTicketAdapter(subdomain="test", email="a@b.com", api_token="tok")
    a._session = _mock_sess(post=_mock_resp(201, {"ticket": {"id": 42}}))
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["ticket_id"] == 42


# --- freshdesk-ticket ---
from picard.adapters.freshdesk_ticket_adapter import FreshdeskTicketAdapter

def test_freshdesk_profile():
    p = FreshdeskTicketAdapter().profile()
    assert p.name == "freshdesk-ticket"

@pytest.mark.asyncio
async def test_freshdesk_write():
    a = FreshdeskTicketAdapter(domain="test", api_key="tok")
    a._session = _mock_sess(post=_mock_resp(201, {"id": 7}))
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["ticket_id"] == 7


# --- intercom-note ---
from picard.adapters.intercom_note_adapter import IntercomNoteAdapter

def test_intercom_profile():
    p = IntercomNoteAdapter().profile()
    assert p.name == "intercom-note"

@pytest.mark.asyncio
async def test_intercom_cache():
    a = IntercomNoteAdapter(access_token="tok")
    a._cache["c1"] = CHUNK
    from picard.adapters.base import StoredChunkRef
    ref = StoredChunkRef(adapter_name="intercom-note", location=json.dumps({"conv_id": "c1"}))
    result = await a.read_chunk(ref)
    assert result == CHUNK


# --- gitlab-snippet ---
from picard.adapters.gitlab_snippet_adapter import GitLabSnippetAdapter

def test_gitlab_snippet_profile():
    p = GitLabSnippetAdapter().profile()
    assert p.name == "gitlab-snippet"

@pytest.mark.asyncio
async def test_gitlab_snippet_write():
    a = GitLabSnippetAdapter(access_token="tok")
    a._session = _mock_sess(post=_mock_resp(201, {"id": 55}))
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["snippet_id"] == 55


# --- bitbucket-snippet ---
from picard.adapters.bitbucket_snippet_adapter import BitbucketSnippetAdapter

def test_bitbucket_snippet_profile():
    p = BitbucketSnippetAdapter().profile()
    assert p.name == "bitbucket-snippet"


# --- mailchimp-campaign ---
from picard.adapters.mailchimp_campaign_adapter import MailchimpCampaignAdapter

def test_mailchimp_profile():
    p = MailchimpCampaignAdapter().profile()
    assert p.name == "mailchimp-campaign"

@pytest.mark.asyncio
async def test_mailchimp_write():
    a = MailchimpCampaignAdapter(api_key="k", server_prefix="us1", list_id="l1")
    post1 = _mock_resp(200, {"id": "camp123"})
    put1 = _mock_resp(200, {})
    a._session = _mock_sess(post=post1, put=put1)
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["campaign_id"] == "camp123"


# --- sendgrid-template ---
from picard.adapters.sendgrid_template_adapter import SendgridTemplateAdapter

def test_sendgrid_profile():
    p = SendgridTemplateAdapter().profile()
    assert p.name == "sendgrid-template"


# --- mailgun-message ---
from picard.adapters.mailgun_message_adapter import MailgunMessageAdapter

def test_mailgun_profile():
    p = MailgunMessageAdapter().profile()
    assert p.name == "mailgun-message"

@pytest.mark.asyncio
async def test_mailgun_cache():
    a = MailgunMessageAdapter()
    a._cache["mid1"] = CHUNK
    from picard.adapters.base import StoredChunkRef
    ref = StoredChunkRef(adapter_name="mailgun-message", location=json.dumps({"msg_id": "mid1"}))
    result = await a.read_chunk(ref)
    assert result == CHUNK


# --- misskey-note ---
from picard.adapters.misskey_note_adapter import MisskeyNoteAdapter

def test_misskey_profile():
    p = MisskeyNoteAdapter().profile()
    assert p.name == "misskey-note"

@pytest.mark.asyncio
async def test_misskey_write():
    a = MisskeyNoteAdapter(access_token="tok")
    a._session = _mock_sess(post=_mock_resp(200, {"createdNote": {"id": "note1"}}))
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["note_id"] == "note1"


# --- pixelfed-post ---
from picard.adapters.pixelfed_post_adapter import PixelfedPostAdapter

def test_pixelfed_profile():
    p = PixelfedPostAdapter().profile()
    assert p.name == "pixelfed-post"

@pytest.mark.asyncio
async def test_pixelfed_cache():
    a = PixelfedPostAdapter()
    a._cache["s1"] = CHUNK
    from picard.adapters.base import StoredChunkRef
    ref = StoredChunkRef(adapter_name="pixelfed-post", location=json.dumps({"status_id": "s1"}))
    assert await a.read_chunk(ref) == CHUNK


# --- friendica-post ---
from picard.adapters.friendica_post_adapter import FriendicaPostAdapter

def test_friendica_profile():
    p = FriendicaPostAdapter().profile()
    assert p.name == "friendica-post"


# --- diaspora-post ---
from picard.adapters.diaspora_post_adapter import DiasporaPostAdapter

def test_diaspora_profile():
    p = DiasporaPostAdapter().profile()
    assert p.name == "diaspora-post"

@pytest.mark.asyncio
async def test_diaspora_cache():
    a = DiasporaPostAdapter()
    a._cache["p1"] = CHUNK
    from picard.adapters.base import StoredChunkRef
    ref = StoredChunkRef(adapter_name="diaspora-post", location=json.dumps({"post_id": "p1"}))
    assert await a.read_chunk(ref) == CHUNK


# --- woodpecker-secret ---
from picard.adapters.woodpecker_secret_adapter import WoodpeckerSecretAdapter

def test_woodpecker_profile():
    p = WoodpeckerSecretAdapter().profile()
    assert p.name == "woodpecker-secret"

@pytest.mark.asyncio
async def test_woodpecker_write():
    a = WoodpeckerSecretAdapter(server_url="http://ci.example.com", token="tok", org="myorg")
    a._session = _mock_sess(post=_mock_resp(200, {}))
    ref = await a.write_chunk(CHUNK)
    assert json.loads(ref.location)["chunk"] == CHUNK
