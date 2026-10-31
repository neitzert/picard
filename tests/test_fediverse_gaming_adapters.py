"""Credential-guarded tests for Fediverse and gaming adapters."""

import os
import pytest

CHUNK = "PCHK:2:test-manifest-fg:0:1:1:dGVzdC1kYXRh"


# --- PeerTube ---

@pytest.mark.skipif(not os.getenv("PEERTUBE_URL"), reason="PEERTUBE_URL not set")
@pytest.mark.asyncio
async def test_peertube_caption_roundtrip():
    from picard.adapters.peertube_caption_adapter import PeerTubeCaptionAdapter
    adapter = PeerTubeCaptionAdapter(
        instance_url=os.environ["PEERTUBE_URL"],
        username=os.environ["PEERTUBE_USERNAME"],
        password=os.environ["PEERTUBE_PASSWORD"],
        video_uuid=os.environ["PEERTUBE_VIDEO_UUID"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- Castopod ---

@pytest.mark.skipif(not os.getenv("CASTOPOD_URL"), reason="CASTOPOD_URL not set")
@pytest.mark.asyncio
async def test_castopod_episode_roundtrip():
    from picard.adapters.castopod_episode_adapter import CastopodEpisodeAdapter
    adapter = CastopodEpisodeAdapter(
        api_url=os.environ["CASTOPOD_URL"],
        username=os.environ["CASTOPOD_USERNAME"],
        password=os.environ["CASTOPOD_PASSWORD"],
        podcast_id=os.environ["CASTOPOD_PODCAST_ID"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- Diaspora ---

@pytest.mark.skipif(not os.getenv("DIASPORA_POD_URL"), reason="DIASPORA_POD_URL not set")
@pytest.mark.asyncio
async def test_diaspora_post_roundtrip():
    from picard.adapters.diaspora_post_adapter import DiasporaPostAdapter
    adapter = DiasporaPostAdapter(
        pod_url=os.environ["DIASPORA_POD_URL"],
        access_token=os.environ["DIASPORA_ACCESS_TOKEN"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- Friendica ---

@pytest.mark.skipif(not os.getenv("FRIENDICA_URL"), reason="FRIENDICA_URL not set")
@pytest.mark.asyncio
async def test_friendica_post_roundtrip():
    from picard.adapters.friendica_post_adapter import FriendicaPostAdapter
    adapter = FriendicaPostAdapter(
        instance_url=os.environ["FRIENDICA_URL"],
        username=os.environ["FRIENDICA_USERNAME"],
        password=os.environ["FRIENDICA_PASSWORD"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- Hubzilla ---

@pytest.mark.skipif(not os.getenv("HUBZILLA_URL"), reason="HUBZILLA_URL not set")
@pytest.mark.asyncio
async def test_hubzilla_channel_roundtrip():
    from picard.adapters.hubzilla_channel_adapter import HubzillaChannelAdapter
    adapter = HubzillaChannelAdapter(
        api_url=os.environ["HUBZILLA_URL"],
        channel_nick=os.environ["HUBZILLA_CHANNEL"],
        api_token=os.environ["HUBZILLA_API_TOKEN"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- Calckey ---

@pytest.mark.skipif(not os.getenv("CALCKEY_URL"), reason="CALCKEY_URL not set")
@pytest.mark.asyncio
async def test_calckey_note_roundtrip():
    from picard.adapters.calckey_note_adapter import CalckeyNoteAdapter
    adapter = CalckeyNoteAdapter(
        instance_url=os.environ["CALCKEY_URL"],
        api_token=os.environ["CALCKEY_API_TOKEN"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- Funkwhale ---

@pytest.mark.skipif(not os.getenv("FUNKWHALE_URL"), reason="FUNKWHALE_URL not set")
@pytest.mark.asyncio
async def test_funkwhale_track_roundtrip():
    from picard.adapters.funkwhale_track_adapter import FunkwhaleTrackAdapter
    adapter = FunkwhaleTrackAdapter(
        api_url=os.environ["FUNKWHALE_URL"],
        username=os.environ["FUNKWHALE_USERNAME"],
        password=os.environ["FUNKWHALE_PASSWORD"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- BookWyrm ---

@pytest.mark.skipif(not os.getenv("BOOKWYRM_URL"), reason="BOOKWYRM_URL not set")
@pytest.mark.asyncio
async def test_bookwyrm_shelf_roundtrip():
    from picard.adapters.bookwyrm_shelf_adapter import BookwyrmShelfAdapter
    adapter = BookwyrmShelfAdapter(
        api_url=os.environ["BOOKWYRM_URL"],
        api_token=os.environ["BOOKWYRM_API_TOKEN"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- itch.io ---

@pytest.mark.skipif(not os.getenv("ITCH_API_KEY"), reason="ITCH_API_KEY not set")
@pytest.mark.asyncio
async def test_itch_devlog_roundtrip():
    from picard.adapters.itch_devlog_adapter import ItchDevlogAdapter
    adapter = ItchDevlogAdapter(
        api_key=os.environ["ITCH_API_KEY"],
        game_id=os.environ["ITCH_GAME_ID"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- Twitch ---

@pytest.mark.skipif(not os.getenv("TWITCH_CLIENT_ID"), reason="TWITCH_CLIENT_ID not set")
@pytest.mark.asyncio
async def test_twitch_prediction_roundtrip():
    from picard.adapters.twitch_prediction_adapter import TwitchPredictionAdapter
    adapter = TwitchPredictionAdapter(
        client_id=os.environ["TWITCH_CLIENT_ID"],
        oauth_token=os.environ["TWITCH_OAUTH_TOKEN"],
        broadcaster_id=os.environ["TWITCH_BROADCASTER_ID"],
    )
    ref = await adapter.write_chunk(CHUNK[:80])
    result = await adapter.read_chunk(ref)
    assert result.startswith("PCHK")
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- Steam Workshop (mock only, never live) ---

@pytest.mark.asyncio
async def test_steam_workshop_health_check_false():
    from unittest.mock import AsyncMock, MagicMock
    from picard.adapters.steam_workshop_adapter import SteamWorkshopAdapter
    adapter = SteamWorkshopAdapter(api_key="test", app_id=0)
    mock_resp = AsyncMock()
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_resp.status = 503
    mock_session = AsyncMock()
    mock_session.closed = False
    mock_session.get = MagicMock(return_value=mock_resp)
    adapter._session = mock_session
    result = await adapter.health_check()
    assert result is False


@pytest.mark.asyncio
async def test_steam_workshop_mock_write():
    from unittest.mock import AsyncMock, MagicMock
    from picard.adapters.steam_workshop_adapter import SteamWorkshopAdapter
    adapter = SteamWorkshopAdapter(api_key="key", app_id=440)
    mock_resp = AsyncMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.status = 200
    mock_resp.json = AsyncMock(return_value={
        "response": {"publishedfileid": "99999"}
    })
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_session = AsyncMock()
    mock_session.closed = False
    mock_session.post = MagicMock(return_value=mock_resp)
    adapter._session = mock_session
    ref = await adapter.write_chunk(CHUNK)
    import json
    loc = json.loads(ref.location)
    assert loc["item_id"] is not None
    await adapter.close()


# --- Scratch ---

@pytest.mark.skipif(not os.getenv("SCRATCH_SESSION_TOKEN"), reason="SCRATCH_SESSION_TOKEN not set")
@pytest.mark.asyncio
async def test_scratch_project_roundtrip():
    from picard.adapters.scratch_project_adapter import ScratchProjectAdapter
    adapter = ScratchProjectAdapter(
        session_token=os.environ["SCRATCH_SESSION_TOKEN"],
        username=os.environ["SCRATCH_USERNAME"],
        project_id=os.environ["SCRATCH_PROJECT_ID"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.close()


# --- Newgrounds ---

@pytest.mark.skipif(not os.getenv("NEWGROUNDS_APP_ID"), reason="NEWGROUNDS_APP_ID not set")
@pytest.mark.asyncio
async def test_newgrounds_post_roundtrip():
    from picard.adapters.newgrounds_post_adapter import NewgroundsPostAdapter
    adapter = NewgroundsPostAdapter(
        app_id=os.environ["NEWGROUNDS_APP_ID"],
        aes_key=os.environ["NEWGROUNDS_AES_KEY"],
        user_session=os.environ["NEWGROUNDS_USER_SESSION"],
    )
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
    await adapter.close()


# --- Health check smoke tests (no credentials needed) ---

@pytest.mark.asyncio
async def test_all_health_checks_no_crash():
    from picard.adapters.peertube_caption_adapter import PeerTubeCaptionAdapter
    from picard.adapters.castopod_episode_adapter import CastopodEpisodeAdapter
    from picard.adapters.diaspora_post_adapter import DiasporaPostAdapter
    from picard.adapters.friendica_post_adapter import FriendicaPostAdapter
    from picard.adapters.hubzilla_channel_adapter import HubzillaChannelAdapter
    from picard.adapters.calckey_note_adapter import CalckeyNoteAdapter
    from picard.adapters.funkwhale_track_adapter import FunkwhaleTrackAdapter
    from picard.adapters.bookwyrm_shelf_adapter import BookwyrmShelfAdapter
    from picard.adapters.itch_devlog_adapter import ItchDevlogAdapter
    from picard.adapters.twitch_prediction_adapter import TwitchPredictionAdapter
    from picard.adapters.scratch_project_adapter import ScratchProjectAdapter
    from picard.adapters.newgrounds_post_adapter import NewgroundsPostAdapter

    for cls, kwargs in [
        (PeerTubeCaptionAdapter, {}),
        (CastopodEpisodeAdapter, {}),
        (DiasporaPostAdapter, {}),
        (FriendicaPostAdapter, {}),
        (HubzillaChannelAdapter, {}),
        (CalckeyNoteAdapter, {}),
        (FunkwhaleTrackAdapter, {}),
        (BookwyrmShelfAdapter, {}),
        (ItchDevlogAdapter, {}),
        (TwitchPredictionAdapter, {}),
        (ScratchProjectAdapter, {}),
        (NewgroundsPostAdapter, {}),
    ]:
        adapter = cls(**kwargs)
        result = await adapter.health_check()
        assert result is False
        await adapter.close()
