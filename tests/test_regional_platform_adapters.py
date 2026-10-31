"""Tests for regional platform and community adapters."""

import os
import json
import pytest

CHUNK = "PCHK:2:testmanifest001:0:0:1:dGVzdHBheWxvYWQ="


# -- VK post -----------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("VK_ACCESS_TOKEN"), reason="VK_ACCESS_TOKEN not set")
@pytest.mark.asyncio
async def test_vk_post_roundtrip():
    from picard.adapters.vk_post_adapter import VkPostAdapter
    adapter = VkPostAdapter(access_token=os.environ["VK_ACCESS_TOKEN"],
                            owner_id=os.environ.get("VK_OWNER_ID", ""))
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "vk-post"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        chunks = await adapter.list_chunks("testmanifest001")
        assert any(c.location == ref.location for c in chunks)
        assert await adapter.delete_chunk(ref)


def test_vk_post_profile():
    from picard.adapters.vk_post_adapter import VkPostAdapter
    p = VkPostAdapter().profile()
    assert p.name == "vk-post"
    assert p.max_chunk_bytes > 0


# -- Weibo post --------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("WEIBO_ACCESS_TOKEN"), reason="WEIBO_ACCESS_TOKEN not set")
@pytest.mark.asyncio
async def test_weibo_post_roundtrip():
    from picard.adapters.weibo_post_adapter import WeiboPostAdapter
    adapter = WeiboPostAdapter(access_token=os.environ["WEIBO_ACCESS_TOKEN"])
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "weibo-post"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_weibo_post_profile():
    from picard.adapters.weibo_post_adapter import WeiboPostAdapter
    p = WeiboPostAdapter().profile()
    assert p.name == "weibo-post"
    assert p.max_chunk_bytes > 0


# -- LINE message ------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("LINE_CHANNEL_ACCESS_TOKEN"),
                    reason="LINE_CHANNEL_ACCESS_TOKEN not set")
@pytest.mark.asyncio
async def test_line_message_roundtrip():
    from picard.adapters.line_message_adapter import LineMessageAdapter
    adapter = LineMessageAdapter(
        channel_access_token=os.environ["LINE_CHANNEL_ACCESS_TOKEN"],
        user_id=os.environ.get("LINE_USER_ID", ""))
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "line-message"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        chunks = await adapter.list_chunks("testmanifest001")
        assert any(c.location == ref.location for c in chunks)
        assert await adapter.delete_chunk(ref)


def test_line_message_profile():
    from picard.adapters.line_message_adapter import LineMessageAdapter
    p = LineMessageAdapter().profile()
    assert p.name == "line-message"


# -- Kakao note --------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("KAKAO_ACCESS_TOKEN"),
                    reason="KAKAO_ACCESS_TOKEN not set")
@pytest.mark.asyncio
async def test_kakao_note_roundtrip():
    from picard.adapters.kakao_note_adapter import KakaoNoteAdapter
    adapter = KakaoNoteAdapter(access_token=os.environ["KAKAO_ACCESS_TOKEN"])
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "kakao-note"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_kakao_note_profile():
    from picard.adapters.kakao_note_adapter import KakaoNoteAdapter
    p = KakaoNoteAdapter().profile()
    assert p.name == "kakao-note"


# -- Naver Blog --------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("NAVER_ACCESS_TOKEN"),
                    reason="NAVER_ACCESS_TOKEN not set")
@pytest.mark.asyncio
async def test_naver_blog_roundtrip():
    from picard.adapters.naver_blog_adapter import NaverBlogAdapter
    adapter = NaverBlogAdapter(access_token=os.environ["NAVER_ACCESS_TOKEN"])
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "naver-blog"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_naver_blog_profile():
    from picard.adapters.naver_blog_adapter import NaverBlogAdapter
    p = NaverBlogAdapter().profile()
    assert p.name == "naver-blog"


# -- Bilibili desc -----------------------------------------------------------

@pytest.mark.skipif(not os.getenv("BILIBILI_COOKIE"),
                    reason="BILIBILI_COOKIE not set")
@pytest.mark.asyncio
async def test_bilibili_desc_roundtrip():
    from picard.adapters.bilibili_desc_adapter import BilibiliDescAdapter
    adapter = BilibiliDescAdapter(cookie=os.environ["BILIBILI_COOKIE"])
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "bilibili-desc"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_bilibili_desc_profile():
    from picard.adapters.bilibili_desc_adapter import BilibiliDescAdapter
    p = BilibiliDescAdapter().profile()
    assert p.name == "bilibili-desc"


# -- OK.ru post --------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("OKRU_ACCESS_TOKEN"),
                    reason="OKRU_ACCESS_TOKEN not set")
@pytest.mark.asyncio
async def test_ok_ru_post_roundtrip():
    from picard.adapters.ok_ru_post_adapter import OkRuPostAdapter
    adapter = OkRuPostAdapter(
        access_token=os.environ["OKRU_ACCESS_TOKEN"],
        application_key=os.environ.get("OKRU_APP_KEY", ""),
        application_secret_key=os.environ.get("OKRU_APP_SECRET", ""))
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "ok-post"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_ok_ru_post_profile():
    from picard.adapters.ok_ru_post_adapter import OkRuPostAdapter
    p = OkRuPostAdapter().profile()
    assert p.name == "ok-post"


# -- Reddit comment ----------------------------------------------------------

@pytest.mark.skipif(not os.getenv("REDDIT_CLIENT_ID"),
                    reason="REDDIT_CLIENT_ID not set")
@pytest.mark.asyncio
async def test_reddit_comment_roundtrip():
    from picard.adapters.reddit_comment_adapter import RedditCommentAdapter
    adapter = RedditCommentAdapter(
        client_id=os.environ["REDDIT_CLIENT_ID"],
        client_secret=os.environ["REDDIT_CLIENT_SECRET"],
        username=os.environ["REDDIT_USERNAME"],
        password=os.environ["REDDIT_PASSWORD"],
        parent_fullname=os.environ.get("REDDIT_PARENT_FULLNAME", "t3_picard"))
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "reddit-comment"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_reddit_comment_profile():
    from picard.adapters.reddit_comment_adapter import RedditCommentAdapter
    p = RedditCommentAdapter().profile()
    assert p.name == "reddit-comment"


# -- HackerNews comment ------------------------------------------------------

@pytest.mark.skipif(not os.getenv("HN_USERNAME"), reason="HN_USERNAME not set")
@pytest.mark.asyncio
async def test_hn_comment_roundtrip():
    from picard.adapters.hacker_news_comment_adapter import HackerNewsCommentAdapter
    adapter = HackerNewsCommentAdapter(
        username=os.environ["HN_USERNAME"],
        password=os.environ["HN_PASSWORD"],
        parent_id=os.environ.get("HN_PARENT_ID", "1"))
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "hackernews-comment"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_hn_comment_profile():
    from picard.adapters.hacker_news_comment_adapter import HackerNewsCommentAdapter
    p = HackerNewsCommentAdapter().profile()
    assert p.name == "hackernews-comment"


# -- Lobste.rs comment -------------------------------------------------------

@pytest.mark.skipif(not os.getenv("LOBSTERS_API_TOKEN"),
                    reason="LOBSTERS_API_TOKEN not set")
@pytest.mark.asyncio
async def test_lobsters_comment_roundtrip():
    from picard.adapters.lobsters_comment_adapter import LobstersCommentAdapter
    adapter = LobstersCommentAdapter(
        api_token=os.environ["LOBSTERS_API_TOKEN"],
        story_short_id=os.environ.get("LOBSTERS_STORY_ID", "test"))
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "lobsters-comment"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_lobsters_comment_profile():
    from picard.adapters.lobsters_comment_adapter import LobstersCommentAdapter
    p = LobstersCommentAdapter().profile()
    assert p.name == "lobsters-comment"


# -- Lemmy comment -----------------------------------------------------------

@pytest.mark.skipif(not os.getenv("LEMMY_INSTANCE_URL"),
                    reason="LEMMY_INSTANCE_URL not set")
@pytest.mark.asyncio
async def test_lemmy_comment_roundtrip():
    from picard.adapters.lemmy_comment_adapter import LemmyCommentAdapter
    adapter = LemmyCommentAdapter(
        instance_url=os.environ["LEMMY_INSTANCE_URL"],
        username=os.environ["LEMMY_USERNAME"],
        password=os.environ["LEMMY_PASSWORD"],
        post_id=int(os.environ.get("LEMMY_POST_ID", "1")))
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "lemmy-comment"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_lemmy_comment_profile():
    from picard.adapters.lemmy_comment_adapter import LemmyCommentAdapter
    p = LemmyCommentAdapter().profile()
    assert p.name == "lemmy-comment"


# -- Cohost post -------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("COHOST_COOKIE"), reason="COHOST_COOKIE not set")
@pytest.mark.asyncio
async def test_cohost_post_roundtrip():
    from picard.adapters.cohost_post_adapter import CohostPostAdapter
    adapter = CohostPostAdapter(
        cookie=os.environ["COHOST_COOKIE"],
        project_handle=os.environ.get("COHOST_PROJECT", ""))
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "cohost-post"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_cohost_post_profile():
    from picard.adapters.cohost_post_adapter import CohostPostAdapter
    p = CohostPostAdapter().profile()
    assert p.name == "cohost-post"


# -- Pillowfort post ---------------------------------------------------------

@pytest.mark.skipif(not os.getenv("PILLOWFORT_EMAIL"),
                    reason="PILLOWFORT_EMAIL not set")
@pytest.mark.asyncio
async def test_pillowfort_post_roundtrip():
    from picard.adapters.pillowfort_post_adapter import PillowfortPostAdapter
    adapter = PillowfortPostAdapter(
        email=os.environ["PILLOWFORT_EMAIL"],
        password=os.environ["PILLOWFORT_PASSWORD"])
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "pillowfort-post"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_pillowfort_post_profile():
    from picard.adapters.pillowfort_post_adapter import PillowfortPostAdapter
    p = PillowfortPostAdapter().profile()
    assert p.name == "pillowfort-post"


# -- SpaceHey profile --------------------------------------------------------

@pytest.mark.skipif(not os.getenv("SPACEHEY_SESSION_COOKIE"),
                    reason="SPACEHEY_SESSION_COOKIE not set")
@pytest.mark.asyncio
async def test_spacehey_profile_roundtrip():
    from picard.adapters.spacehey_profile_adapter import SpaceheyProfileAdapter
    adapter = SpaceheyProfileAdapter(
        session_cookie=os.environ["SPACEHEY_SESSION_COOKIE"])
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "spacehey-profile"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_spacehey_profile_profile():
    from picard.adapters.spacehey_profile_adapter import SpaceheyProfileAdapter
    p = SpaceheyProfileAdapter().profile()
    assert p.name == "spacehey-profile"


# -- Cara.app post -----------------------------------------------------------

@pytest.mark.skipif(not os.getenv("CARA_EMAIL"), reason="CARA_EMAIL not set")
@pytest.mark.asyncio
async def test_cara_app_roundtrip():
    from picard.adapters.cara_app_adapter import CaraAppAdapter
    adapter = CaraAppAdapter(
        email=os.environ["CARA_EMAIL"],
        password=os.environ["CARA_PASSWORD"])
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "cara-app"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_cara_app_profile():
    from picard.adapters.cara_app_adapter import CaraAppAdapter
    p = CaraAppAdapter().profile()
    assert p.name == "cara-app"


# -- Zenodo record -----------------------------------------------------------

@pytest.mark.skipif(not os.getenv("ZENODO_ACCESS_TOKEN"),
                    reason="ZENODO_ACCESS_TOKEN not set")
@pytest.mark.asyncio
async def test_zenodo_record_roundtrip():
    from picard.adapters.zenodo_record_adapter import ZenodoRecordAdapter
    adapter = ZenodoRecordAdapter(
        access_token=os.environ["ZENODO_ACCESS_TOKEN"],
        sandbox=os.environ.get("ZENODO_SANDBOX", "1") == "1")
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "zenodo-record"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        chunks = await adapter.list_chunks("testmanifest001")
        assert any(c.location == ref.location for c in chunks)
        assert await adapter.delete_chunk(ref)


def test_zenodo_record_profile():
    from picard.adapters.zenodo_record_adapter import ZenodoRecordAdapter
    p = ZenodoRecordAdapter().profile()
    assert p.name == "zenodo-record"
    assert p.max_chunk_bytes >= 100_000


# -- OSF node ----------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("OSF_TOKEN"), reason="OSF_TOKEN not set")
@pytest.mark.asyncio
async def test_osf_node_roundtrip():
    from picard.adapters.osf_node_adapter import OsfNodeAdapter
    adapter = OsfNodeAdapter(
        token=os.environ["OSF_TOKEN"],
        project_id=os.environ.get("OSF_PROJECT_ID", ""))
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "osf-node"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_osf_node_profile():
    from picard.adapters.osf_node_adapter import OsfNodeAdapter
    p = OsfNodeAdapter().profile()
    assert p.name == "osf-node"


# -- Figshare item -----------------------------------------------------------

@pytest.mark.skipif(not os.getenv("FIGSHARE_TOKEN"), reason="FIGSHARE_TOKEN not set")
@pytest.mark.asyncio
async def test_figshare_item_roundtrip():
    from picard.adapters.figshare_item_adapter import FigshareItemAdapter
    adapter = FigshareItemAdapter(token=os.environ["FIGSHARE_TOKEN"])
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "figshare-item"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        chunks = await adapter.list_chunks("testmanifest001")
        assert any(c.location == ref.location for c in chunks)
        assert await adapter.delete_chunk(ref)


def test_figshare_item_profile():
    from picard.adapters.figshare_item_adapter import FigshareItemAdapter
    p = FigshareItemAdapter().profile()
    assert p.name == "figshare-item"
    assert p.max_chunk_bytes >= 100_000


# -- Protocols.io ------------------------------------------------------------

@pytest.mark.skipif(not os.getenv("PROTOCOLS_IO_TOKEN"),
                    reason="PROTOCOLS_IO_TOKEN not set")
@pytest.mark.asyncio
async def test_protocols_io_roundtrip():
    from picard.adapters.protocols_io_adapter import ProtocolsIoAdapter
    adapter = ProtocolsIoAdapter(access_token=os.environ["PROTOCOLS_IO_TOKEN"])
    async with adapter:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == "protocols-io"
        got = await adapter.read_chunk(ref)
        assert got == CHUNK
        assert await adapter.delete_chunk(ref)


def test_protocols_io_profile():
    from picard.adapters.protocols_io_adapter import ProtocolsIoAdapter
    p = ProtocolsIoAdapter().profile()
    assert p.name == "protocols-io"
    assert p.max_chunk_bytes >= 10_000
