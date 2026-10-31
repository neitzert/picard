"""Tests for messaging platform adapters (wave 3)."""
from __future__ import annotations

import os
import pytest

pytestmark = pytest.mark.asyncio


# telegram-bot-message

@pytest.mark.skipif(not os.getenv("TELEGRAM_BOT_TOKEN"), reason="TELEGRAM_BOT_TOKEN not set")
async def test_telegram_bot_message_roundtrip():
    from picard.adapters.telegram_bot_message_adapter import TelegramBotMessageAdapter
    a = TelegramBotMessageAdapter(
        bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
        chat_id=os.environ.get("TELEGRAM_CHAT_ID", ""),
    )
    chunk = "PCHK:2:manifest001:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    assert await a.delete_chunk(ref)
    await a.close()


async def test_telegram_bot_message_inprocess():
    from picard.adapters.telegram_bot_message_adapter import TelegramBotMessageAdapter
    a = TelegramBotMessageAdapter()
    chunk = "PCHK:2:mtest:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    chunks = await a.list_chunks("mtest")
    assert len(chunks) == 1
    assert await a.delete_chunk(ref)
    with pytest.raises(KeyError):
        await a.read_chunk(ref)


async def test_telegram_bot_message_health_no_token():
    from picard.adapters.telegram_bot_message_adapter import TelegramBotMessageAdapter
    a = TelegramBotMessageAdapter()
    assert not await a.health_check()


# telegram-bot-caption

async def test_telegram_bot_caption_inprocess():
    from picard.adapters.telegram_bot_caption_adapter import TelegramBotCaptionAdapter
    a = TelegramBotCaptionAdapter()
    chunk = "PCHK:2:mtest:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    chunks = await a.list_chunks("mtest")
    assert len(chunks) == 1
    assert await a.delete_chunk(ref)


async def test_telegram_bot_caption_profile():
    from picard.adapters.telegram_bot_caption_adapter import TelegramBotCaptionAdapter
    p = TelegramBotCaptionAdapter().profile()
    assert p.name == "telegram-bot-caption"
    assert p.max_chunk_bytes == 1024


# whatsapp-cloud-api

async def test_whatsapp_cloud_api_inprocess():
    from picard.adapters.whatsapp_cloud_api_adapter import WhatsAppCloudApiAdapter
    a = WhatsAppCloudApiAdapter()
    chunk = "PCHK:2:mwap:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    assert await a.delete_chunk(ref)


async def test_whatsapp_cloud_api_health_no_token():
    from picard.adapters.whatsapp_cloud_api_adapter import WhatsAppCloudApiAdapter
    assert not await WhatsAppCloudApiAdapter().health_check()


# slack-canvas

async def test_slack_canvas_inprocess():
    from picard.adapters.slack_canvas_adapter import SlackCanvasAdapter
    a = SlackCanvasAdapter()
    chunk = "PCHK:2:mslack:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    chunks = await a.list_chunks("mslack")
    assert len(chunks) == 1
    assert await a.delete_chunk(ref)


async def test_slack_canvas_health_no_token():
    from picard.adapters.slack_canvas_adapter import SlackCanvasAdapter
    assert not await SlackCanvasAdapter().health_check()


# mattermost-post

async def test_mattermost_post_inprocess():
    from picard.adapters.mattermost_post_adapter import MattermostPostAdapter
    a = MattermostPostAdapter()
    chunk = "PCHK:2:mmmost:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    chunks = await a.list_chunks("mmmost")
    assert len(chunks) == 1
    assert await a.delete_chunk(ref)


async def test_mattermost_post_health_no_url():
    from picard.adapters.mattermost_post_adapter import MattermostPostAdapter
    assert not await MattermostPostAdapter().health_check()


# matrix-message

async def test_matrix_message_inprocess():
    from picard.adapters.matrix_message_adapter import MatrixMessageAdapter
    a = MatrixMessageAdapter()
    chunk = "PCHK:2:mmatrix:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    chunks = await a.list_chunks("mmatrix")
    assert len(chunks) == 1
    assert await a.delete_chunk(ref)


async def test_matrix_message_health_no_creds():
    from picard.adapters.matrix_message_adapter import MatrixMessageAdapter
    assert not await MatrixMessageAdapter().health_check()


# rocketchat-message

async def test_rocketchat_message_inprocess():
    from picard.adapters.rocketchat_message_adapter import RocketChatMessageAdapter
    a = RocketChatMessageAdapter()
    chunk = "PCHK:2:mrocket:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    assert await a.delete_chunk(ref)


async def test_rocketchat_message_health_no_url():
    from picard.adapters.rocketchat_message_adapter import RocketChatMessageAdapter
    assert not await RocketChatMessageAdapter().health_check()


# zulip-message

async def test_zulip_message_inprocess():
    from picard.adapters.zulip_message_adapter import ZulipMessageAdapter
    a = ZulipMessageAdapter()
    chunk = "PCHK:2:mzulip:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    assert await a.delete_chunk(ref)


async def test_zulip_message_health_no_creds():
    from picard.adapters.zulip_message_adapter import ZulipMessageAdapter
    assert not await ZulipMessageAdapter().health_check()


# teams-message

async def test_teams_message_inprocess():
    from picard.adapters.teams_message_adapter import TeamsMessageAdapter
    a = TeamsMessageAdapter()
    chunk = "PCHK:2:mteams:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    assert await a.delete_chunk(ref)


async def test_teams_message_health_no_creds():
    from picard.adapters.teams_message_adapter import TeamsMessageAdapter
    assert not await TeamsMessageAdapter().health_check()


# webex-message

async def test_webex_message_inprocess():
    from picard.adapters.webex_message_adapter import WebexMessageAdapter
    a = WebexMessageAdapter()
    chunk = "PCHK:2:mwebex:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    assert await a.delete_chunk(ref)


async def test_webex_message_health_no_token():
    from picard.adapters.webex_message_adapter import WebexMessageAdapter
    assert not await WebexMessageAdapter().health_check()


# discord-dm

async def test_discord_dm_inprocess():
    from picard.adapters.discord_dm_adapter import DiscordDmAdapter
    a = DiscordDmAdapter()
    chunk = "PCHK:2:mdiscord:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    assert await a.delete_chunk(ref)


async def test_discord_dm_health_no_token():
    from picard.adapters.discord_dm_adapter import DiscordDmAdapter
    assert not await DiscordDmAdapter().health_check()


# signal-note-to-self

async def test_signal_note_to_self_inprocess():
    from picard.adapters.signal_note_to_self_adapter import SignalNoteToSelfAdapter
    a = SignalNoteToSelfAdapter()
    chunk = "PCHK:2:msignal:0:0:1:dGVzdA"
    ref = await a.write_chunk(chunk)
    assert await a.read_chunk(ref) == chunk
    assert await a.delete_chunk(ref)


async def test_signal_note_to_self_health():
    from picard.adapters.signal_note_to_self_adapter import SignalNoteToSelfAdapter
    a = SignalNoteToSelfAdapter()
    result = await a.health_check()
    assert isinstance(result, bool)
