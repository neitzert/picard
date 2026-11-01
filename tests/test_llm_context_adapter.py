import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from picard.adapters.llm_context_adapter import LlmContextAdapter


@pytest.mark.asyncio
async def test_write_requires_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("PICARD_LLM_KEY", raising=False)
    a = LlmContextAdapter()
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        await a.write_chunk("hello-llm")


def _make_session_mock():
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_resp.status = 200

    mock_session = MagicMock()
    mock_session.post = MagicMock(return_value=mock_resp)
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)
    mock_session.get = MagicMock(return_value=mock_resp)
    return mock_session


@pytest.mark.asyncio
async def test_write_read_delete_mocked(monkeypatch):
    monkeypatch.setenv("PICARD_LLM_KEY", "test-key")
    monkeypatch.setenv("PICARD_LLM_MODEL", "gpt-4o-mini")

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)

    mock_session = MagicMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)
    mock_session.post = AsyncMock(return_value=mock_resp)

    with patch("aiohttp.ClientSession", return_value=mock_session):
        a = LlmContextAdapter()
        ref = await a.write_chunk("hello-llm-context")
        assert ref.adapter_name == "llm-context"
        data = await a.read_chunk(ref)
        assert data == "hello-llm-context"
        ok = await a.delete_chunk(ref)
        assert ok
        assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks_mocked(monkeypatch):
    monkeypatch.setenv("PICARD_LLM_KEY", "test-key")

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)

    mock_session = MagicMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)
    mock_session.post = AsyncMock(return_value=mock_resp)

    with patch("aiohttp.ClientSession", return_value=mock_session):
        a = LlmContextAdapter()
        ref = await a.write_chunk("llm-manifest-z-data")
        refs = await a.list_chunks("llm-manifest-z")
        assert any(r.location == ref.location for r in refs)
        await a.delete_chunk(ref)
