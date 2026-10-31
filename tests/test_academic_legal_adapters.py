"""Tests for scientific/academic and legal/payment protocol adapters.

All tests are mocked -- no live API calls are made.
Live-credential tests are skipped unless the relevant env var is set.
"""
from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sample_chunk(manifest_id: str = "m1") -> str:
    return f"PCHK:1:{manifest_id}:0:0:1:dGVzdA=="


def _mock_response(status: int = 200, json_data=None, text_data: str = ""):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    if json_data is not None:
        resp.json = AsyncMock(return_value=json_data)
    resp.text = AsyncMock(return_value=text_data)
    return resp


def _make_context(resp):
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(return_value=resp)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx


# ===========================================================================
# Zenodo record adapter
# ===========================================================================

from picard.adapters.zenodo_record_adapter import ZenodoRecordAdapter


@pytest.mark.asyncio
class TestZenodoRecordAdapter:
    def _adapter(self):
        return ZenodoRecordAdapter(token="test-zen-token")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "zenodo-record"
        assert p.persistent is True
        assert p.max_chunk_bytes > 0

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(json_data={"id": 12345})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "zenodo-record"
        loc = json.loads(ref.location)
        assert loc["deposition_id"] == "12345"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        a = self._adapter()
        enc = _sample_chunk()
        a._reg["tok"] = enc
        ref = StoredChunkRef(
            adapter_name="zenodo-record",
            location=json.dumps({"token": "tok", "deposition_id": "99",
                                 "manifest": "m1"}),
        )
        del_resp = _mock_response(status=204)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(return_value=_make_context(del_resp))
            result = await a.delete_chunk(ref)
        assert result is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="zenodo-record",
            location=json.dumps({"token": "tok", "deposition_id": "99",
                                 "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(side_effect=Exception("network error"))
            result = await a.delete_chunk(ref)
        assert result is False

    async def test_list_chunks(self):
        a = self._adapter()
        enc = _sample_chunk("m1")
        items = [
            {"id": 1, "title": "picard:abc", "metadata": {"title": "picard:abc"}},
        ]
        list_resp = _mock_response(json_data=items)
        get_resp = _mock_response(json_data={"metadata": {"description": enc}})
        call_count = 0

        def side_effect_get(url, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _make_context(list_resp)
            return _make_context(get_resp)

        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(side_effect=side_effect_get)
            refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_list_chunks_empty(self):
        a = self._adapter()
        list_resp = _mock_response(json_data=[])
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(list_resp))
            refs = await a.list_chunks("m1")
        assert refs == []

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200, json_data=[])
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_token(self):
        a = ZenodoRecordAdapter(token="")
        assert await a.health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# OSF node adapter
# ===========================================================================

from picard.adapters.osf_node_adapter import OsfNodeAdapter


@pytest.mark.asyncio
class TestOsfNodeAdapter:
    def _adapter(self):
        return OsfNodeAdapter(token="test-osf-token")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "osf-node"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(json_data={"data": {"id": "node123"}})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "osf-node"
        loc = json.loads(ref.location)
        assert loc["node_id"] == "node123"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="osf-node",
            location=json.dumps({"token": "t1", "node_id": "nid1",
                                 "manifest": "m1"}),
        )
        del_resp = _mock_response(status=204)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(return_value=_make_context(del_resp))
            assert await a.delete_chunk(ref) is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="osf-node",
            location=json.dumps({"token": "t1", "node_id": "nid1",
                                 "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(side_effect=Exception("fail"))
            assert await a.delete_chunk(ref) is False

    async def test_list_chunks(self):
        a = self._adapter()
        enc = _sample_chunk("m1")
        page1 = {"data": [{"id": "n1", "attributes": {"title": "picard:tok1"}}],
                 "links": {"next": None}}
        detail = {"data": {"attributes": {"description": enc}}}
        call_count = 0

        def side_effect(url, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _make_context(_mock_response(json_data=page1))
            return _make_context(_mock_response(json_data=detail))

        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(side_effect=side_effect)
            refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200, json_data={})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_token(self):
        assert await OsfNodeAdapter(token="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# figshare item adapter
# ===========================================================================

from picard.adapters.figshare_item_adapter import FigshareItemAdapter


@pytest.mark.asyncio
class TestFigshareItemAdapter:
    def _adapter(self):
        return FigshareItemAdapter(token="test-fig-token")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "figshare-item"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(json_data={"entity_id": 55555})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "figshare-item"
        loc = json.loads(ref.location)
        assert loc["article_id"] == "55555"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="figshare-item",
            location=json.dumps({"token": "t", "article_id": "1",
                                 "manifest": "m1"}),
        )
        del_resp = _mock_response(status=204)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(return_value=_make_context(del_resp))
            assert await a.delete_chunk(ref) is True

    async def test_list_chunks(self):
        a = self._adapter()
        enc = _sample_chunk("m1")
        items = [{"id": 1, "title": "picard:tok1"}]
        detail = {"description": enc}
        call_count = 0

        def side_effect(url, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _make_context(_mock_response(json_data=items))
            return _make_context(_mock_response(json_data=detail))

        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(side_effect=side_effect)
            refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200, json_data={})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_token(self):
        assert await FigshareItemAdapter(token="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# arXiv submission adapter
# ===========================================================================

from picard.adapters.arxiv_submission_adapter import ArxivSubmissionAdapter


@pytest.mark.asyncio
class TestArxivSubmissionAdapter:
    def _adapter(self):
        return ArxivSubmissionAdapter(username="user", password="pass")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "arxiv-submission"
        assert p.max_chunk_bytes == 32768

    async def test_write_and_read_from_cache(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(status=201, text_data="<entry>ok</entry>")
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "arxiv-submission"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="arxiv-submission",
            location=json.dumps({"token": "t", "submission_id": "t",
                                 "manifest": "m1"}),
        )
        del_resp = _mock_response(status=200)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(return_value=_make_context(del_resp))
            assert await a.delete_chunk(ref) is True

    async def test_list_chunks_returns_empty(self):
        a = self._adapter()
        refs = await a.list_chunks("m1")
        assert refs == []

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_creds(self):
        assert await ArxivSubmissionAdapter(username="", password="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# DataCite DOI adapter
# ===========================================================================

from picard.adapters.datacite_doi_adapter import DataciteDoiAdapter


@pytest.mark.asyncio
class TestDataciteDoiAdapter:
    def _adapter(self):
        return DataciteDoiAdapter(client_id="client.test", password="pass")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "datacite-doi"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(json_data={"data": {"id": "10.82433/picard-abc"}})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "datacite-doi"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="datacite-doi",
            location=json.dumps({"token": "t", "doi_id": "10.x/y",
                                 "manifest": "m1"}),
        )
        del_resp = _mock_response(status=204)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(return_value=_make_context(del_resp))
            assert await a.delete_chunk(ref) is True

    async def test_list_chunks(self):
        a = self._adapter()
        enc = _sample_chunk("m1")
        body = {
            "data": [{
                "id": "10.82433/picard-t",
                "attributes": {
                    "titles": [{"title": "picard:tok1"}],
                    "descriptions": [{"description": enc}],
                },
            }],
            "links": {"next": None},
        }
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(
                _mock_response(json_data=body)))
            refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_creds(self):
        assert await DataciteDoiAdapter(client_id="", password="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# ORCID work adapter
# ===========================================================================

from picard.adapters.orcid_work_adapter import OrcidWorkAdapter


@pytest.mark.asyncio
class TestOrcidWorkAdapter:
    def _adapter(self):
        return OrcidWorkAdapter(token="tok", orcid_id="0000-0000-0000-0001")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "orcid-work"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(json_data={"put-code": 111})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "orcid-work"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="orcid-work",
            location=json.dumps({"token": "t", "put_code": "111",
                                 "orcid_id": "0000-0000-0000-0001",
                                 "manifest": "m1"}),
        )
        del_resp = _mock_response(status=204)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(return_value=_make_context(del_resp))
            assert await a.delete_chunk(ref) is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="orcid-work",
            location=json.dumps({"token": "t", "put_code": "111",
                                 "orcid_id": "0000-0000-0000-0001",
                                 "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(side_effect=Exception("fail"))
            assert await a.delete_chunk(ref) is False

    async def test_list_chunks(self):
        a = self._adapter()
        enc = _sample_chunk("m1")
        a._reg["tok1"] = enc
        body = {
            "group": [{
                "work-summary": [{
                    "title": {"title": {"value": "picard:tok1"}},
                    "put-code": 111,
                }]
            }]
        }
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(
                _mock_response(json_data=body)))
            refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200, json_data={})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_creds(self):
        assert await OrcidWorkAdapter(token="", orcid_id="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# DocuSign envelope adapter
# ===========================================================================

from picard.adapters.docusign_envelope_adapter import DocusignEnvelopeAdapter


@pytest.mark.asyncio
class TestDocusignEnvelopeAdapter:
    def _adapter(self):
        return DocusignEnvelopeAdapter(
            access_token="tok", account_id="acc123")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "docusign-envelope"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(json_data={"envelopeId": "env-abc"})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "docusign-envelope"
        loc = json.loads(ref.location)
        assert loc["envelope_id"] == "env-abc"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="docusign-envelope",
            location=json.dumps({"token": "t", "envelope_id": "env-1",
                                 "manifest": "m1"}),
        )
        put_resp = _mock_response(status=200)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.put = MagicMock(return_value=_make_context(put_resp))
            assert await a.delete_chunk(ref) is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="docusign-envelope",
            location=json.dumps({"token": "t", "envelope_id": "env-1",
                                 "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.put = MagicMock(side_effect=Exception("fail"))
            assert await a.delete_chunk(ref) is False

    async def test_list_chunks(self):
        a = self._adapter()
        enc = _sample_chunk("m1")
        body = {
            "envelopes": [{
                "envelopeId": "env-1",
                "emailSubject": "picard:tok1",
                "emailBlurb": enc,
            }],
        }
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(
                _mock_response(json_data=body)))
            refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200, json_data={})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_creds(self):
        assert await DocusignEnvelopeAdapter(
            access_token="", account_id="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# HelloSign signature request adapter
# ===========================================================================

from picard.adapters.hellosign_signature_request_adapter import HellosignSignatureRequestAdapter


@pytest.mark.asyncio
class TestHellosignSignatureRequestAdapter:
    def _adapter(self):
        return HellosignSignatureRequestAdapter(api_key="test-api-key")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "hellosign-signature-request"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(json_data={
            "signature_request": {
                "signature_request_id": "sr-123",
                "message": enc,
            }
        })
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "hellosign-signature-request"
        loc = json.loads(ref.location)
        assert loc["request_id"] == "sr-123"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="hellosign-signature-request",
            location=json.dumps({"token": "t", "request_id": "sr-1",
                                 "manifest": "m1"}),
        )
        cancel_resp = _mock_response(status=200)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(cancel_resp))
            assert await a.delete_chunk(ref) is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="hellosign-signature-request",
            location=json.dumps({"token": "t", "request_id": "sr-1",
                                 "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(side_effect=Exception("fail"))
            assert await a.delete_chunk(ref) is False

    async def test_list_chunks(self):
        a = self._adapter()
        enc = _sample_chunk("m1")
        body = {
            "signature_requests": [{
                "signature_request_id": "sr-1",
                "title": "picard:tok1",
                "message": enc,
            }],
            "list_info": {"num_pages": 1},
        }
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(
                _mock_response(json_data=body)))
            refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200, json_data={})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_key(self):
        assert await HellosignSignatureRequestAdapter(api_key="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# Recurly account note adapter
# ===========================================================================

from picard.adapters.recurly_account_note_adapter import RecurlyAccountNoteAdapter


@pytest.mark.asyncio
class TestRecurlyAccountNoteAdapter:
    def _adapter(self):
        return RecurlyAccountNoteAdapter(api_key="recurly-test-key")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "recurly-account-note"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        acct_resp = _mock_response(json_data={"code": "picard-abc"})
        note_resp = _mock_response(json_data={"id": "note-1", "message": enc})
        call_count = 0

        def post_side_effect(url, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _make_context(acct_resp)
            return _make_context(note_resp)

        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(side_effect=post_side_effect)
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "recurly-account-note"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="recurly-account-note",
            location=json.dumps({"token": "t", "account_code": "picard-t",
                                 "note_id": "n1", "manifest": "m1"}),
        )
        del_resp = _mock_response(status=204)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(return_value=_make_context(del_resp))
            assert await a.delete_chunk(ref) is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="recurly-account-note",
            location=json.dumps({"token": "t", "account_code": "picard-t",
                                 "note_id": "n1", "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(side_effect=Exception("fail"))
            assert await a.delete_chunk(ref) is False

    async def test_health_check_no_key(self):
        assert await RecurlyAccountNoteAdapter(api_key="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# Chargebee note adapter
# ===========================================================================

from picard.adapters.chargebee_note_adapter import ChargebeeNoteAdapter


@pytest.mark.asyncio
class TestChargebeeNoteAdapter:
    def _adapter(self):
        return ChargebeeNoteAdapter(api_key="cb-key", site="test-site")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "chargebee-note"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        customer_resp = _mock_response(json_data={"customer": {"id": "picard-abc"}})
        note_resp = _mock_response(json_data={"note": {"id": "note-1", "note": enc}})
        call_count = 0

        def post_side_effect(url, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _make_context(customer_resp)
            return _make_context(note_resp)

        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(side_effect=post_side_effect)
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "chargebee-note"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="chargebee-note",
            location=json.dumps({"token": "t", "customer_id": "picard-t",
                                 "note_id": "n1", "manifest": "m1"}),
        )
        del_resp = _mock_response(status=200)
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(return_value=_make_context(del_resp))
            assert await a.delete_chunk(ref) is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="chargebee-note",
            location=json.dumps({"token": "t", "customer_id": "picard-t",
                                 "note_id": "n1", "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.delete = MagicMock(side_effect=Exception("fail"))
            assert await a.delete_chunk(ref) is False

    async def test_health_check_no_creds(self):
        assert await ChargebeeNoteAdapter(api_key="", site="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# Braintree customer adapter
# ===========================================================================

from picard.adapters.braintree_customer_adapter import BraintreeCustomerAdapter


@pytest.mark.asyncio
class TestBraintreeCustomerAdapter:
    def _adapter(self):
        return BraintreeCustomerAdapter(
            merchant_id="merchant", public_key="pub", private_key="priv")

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "braintree-customer"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        gql_resp = _mock_response(json_data={
            "data": {"createCustomer": {"customer": {"id": "cust-1", "company": enc}}}
        })
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(gql_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "braintree-customer"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="braintree-customer",
            location=json.dumps({"token": "t", "customer_id": "c1",
                                 "manifest": "m1"}),
        )
        del_resp = _mock_response(status=200, json_data={"data": {"deleteCustomer": {}}})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(del_resp))
            assert await a.delete_chunk(ref) is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="braintree-customer",
            location=json.dumps({"token": "t", "customer_id": "c1",
                                 "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(side_effect=Exception("fail"))
            assert await a.delete_chunk(ref) is False

    async def test_list_chunks_empty(self):
        a = self._adapter()
        refs = await a.list_chunks("m1")
        assert refs == []

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200, json_data={"data": {"ping": "pong"}})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_creds(self):
        assert await BraintreeCustomerAdapter(
            merchant_id="", public_key="", private_key="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# Gitea issue adapter
# ===========================================================================

from picard.adapters.gitea_issue_adapter import GiteaIssueAdapter


@pytest.mark.asyncio
class TestGiteaIssueAdapter:
    def _adapter(self):
        return GiteaIssueAdapter(
            token="test-token",
            base_url="https://gitea.example.com",
            owner="testuser",
            repo="testrepo",
        )

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "gitea-issue"
        assert p.persistent is True
        assert p.max_chunk_bytes == 65536

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(json_data={"number": 42, "body": enc})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "gitea-issue"
        loc = json.loads(ref.location)
        assert loc["issue_number"] == "42"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="gitea-issue",
            location=json.dumps({"token": "t", "issue_number": "7",
                                 "manifest": "m1"}),
        )
        patch_resp = _mock_response(status=201, json_data={"number": 7})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.patch = MagicMock(return_value=_make_context(patch_resp))
            assert await a.delete_chunk(ref) is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="gitea-issue",
            location=json.dumps({"token": "t", "issue_number": "7",
                                 "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.patch = MagicMock(side_effect=Exception("fail"))
            assert await a.delete_chunk(ref) is False

    async def test_list_chunks(self):
        a = self._adapter()
        enc = _sample_chunk("m1")
        items = [{"number": 1, "title": "picard:tok1", "body": enc}]
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(
                _mock_response(json_data=items)))
            refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_list_chunks_empty(self):
        a = self._adapter()
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(
                _mock_response(json_data=[])))
            refs = await a.list_chunks("m1")
        assert refs == []

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200, json_data={"login": "testuser"})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_token(self):
        assert await GiteaIssueAdapter(token="", base_url="",
                                       owner="", repo="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()


# ===========================================================================
# Forgejo issue adapter
# ===========================================================================

from picard.adapters.forgejo_issue_adapter import ForgejoIssueAdapter


@pytest.mark.asyncio
class TestForgejoIssueAdapter:
    def _adapter(self):
        return ForgejoIssueAdapter(
            token="test-token",
            base_url="https://forgejo.example.com",
            owner="testuser",
            repo="testrepo",
        )

    def test_profile(self):
        p = self._adapter().profile()
        assert p.name == "forgejo-issue"
        assert p.persistent is True
        assert p.max_chunk_bytes == 65536

    async def test_write_and_read(self):
        a = self._adapter()
        enc = _sample_chunk()
        post_resp = _mock_response(json_data={"number": 7, "body": enc})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.post = MagicMock(return_value=_make_context(post_resp))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "forgejo-issue"
        loc = json.loads(ref.location)
        assert loc["issue_number"] == "7"
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_ok(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="forgejo-issue",
            location=json.dumps({"token": "t", "issue_number": "3",
                                 "manifest": "m1"}),
        )
        patch_resp = _mock_response(status=200, json_data={"number": 3})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.patch = MagicMock(return_value=_make_context(patch_resp))
            assert await a.delete_chunk(ref) is True

    async def test_delete_exception(self):
        a = self._adapter()
        ref = StoredChunkRef(
            adapter_name="forgejo-issue",
            location=json.dumps({"token": "t", "issue_number": "3",
                                 "manifest": "m1"}),
        )
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.patch = MagicMock(side_effect=Exception("fail"))
            assert await a.delete_chunk(ref) is False

    async def test_list_chunks(self):
        a = self._adapter()
        enc = _sample_chunk("m1")
        items = [{"number": 1, "title": "picard:tok1", "body": enc}]
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(
                _mock_response(json_data=items)))
            refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_list_chunks_empty(self):
        a = self._adapter()
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(
                _mock_response(json_data=[])))
            refs = await a.list_chunks("m1")
        assert refs == []

    async def test_health_check_ok(self):
        a = self._adapter()
        resp = _mock_response(status=200, json_data={"login": "testuser"})
        with patch("aiohttp.ClientSession") as mock_cls:
            session = AsyncMock()
            mock_cls.return_value = session
            session.get = MagicMock(return_value=_make_context(resp))
            assert await a.health_check() is True

    async def test_health_check_no_token(self):
        assert await ForgejoIssueAdapter(token="", base_url="",
                                         owner="", repo="").health_check() is False

    async def test_close(self):
        a = self._adapter()
        mock_session = AsyncMock()
        a._session = mock_session
        await a.close()
        mock_session.close.assert_called_once()
