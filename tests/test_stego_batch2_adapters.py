"""Tests for file-format steganography adapters -- 0.5.0 batch 2."""

from __future__ import annotations

import asyncio
import pytest

CHUNK_PCHK = "PCHK:2:testmanifest:0:0:3:dGVzdA=="
CHUNK_LONG = "PCHK:2:testmanifest:0:1:3:" + "x" * 400
CHUNK_OPAQUE = "opaque-no-pchk-header"


class TestTiffIfd:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.tiff_ifd_adapter import TiffIfdAdapter
        return TiffIfdAdapter(tmp_path)

    def test_profile(self, adapter):
        p = adapter.profile()
        assert p.name == "tiff-ifd"
        assert p.persistent is True

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith('.tiff"}'.replace("\\\\", "\\"))
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_round_trip_long(self, adapter):
        ref = await adapter.write_chunk(CHUNK_LONG)
        assert await adapter.read_chunk(ref) == CHUNK_LONG

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True
        assert await adapter.delete_chunk(ref) is False

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        refs = await adapter.list_chunks("testmanifest")
        assert len(refs) == 1

    @pytest.mark.asyncio
    async def test_health(self, adapter):
        assert await adapter.health_check() is True


class TestMp4Free:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.mp4_free_adapter import Mp4FreeAdapter
        return Mp4FreeAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "mp4-free"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_round_trip_opaque(self, adapter):
        ref = await adapter.write_chunk(CHUNK_OPAQUE)
        assert await adapter.read_chunk(ref) == CHUNK_OPAQUE

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True
        assert await adapter.delete_chunk(ref) is False

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        refs = await adapter.list_chunks("testmanifest")
        assert len(refs) == 1

    @pytest.mark.asyncio
    async def test_mp4_magic(self, adapter, tmp_path):
        import json
        from pathlib import Path
        ref = await adapter.write_chunk(CHUNK_PCHK)
        path = Path(json.loads(ref.location)["path"])
        data = path.read_bytes()
        assert data[4:8] == b"ftyp"


class TestFlvMetadata:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.flv_metadata_adapter import FlvMetadataAdapter
        return FlvMetadataAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "flv-metadata"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1

    @pytest.mark.asyncio
    async def test_flv_magic(self, adapter, tmp_path):
        import json
        from pathlib import Path
        ref = await adapter.write_chunk(CHUNK_PCHK)
        path = Path(json.loads(ref.location)["path"])
        assert path.read_bytes()[:3] == b"FLV"


class TestAiffAnno:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.aiff_anno_adapter import AiffAnnoAdapter
        return AiffAnnoAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "aiff-anno"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1

    @pytest.mark.asyncio
    async def test_aiff_magic(self, adapter, tmp_path):
        import json
        from pathlib import Path
        ref = await adapter.write_chunk(CHUNK_PCHK)
        path = Path(json.loads(ref.location)["path"])
        assert path.read_bytes()[:4] == b"FORM"


class TestMp3Apev2:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.mp3_apev2_adapter import Mp3Apev2Adapter
        return Mp3Apev2Adapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "mp3-apev2"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1

    @pytest.mark.asyncio
    async def test_health(self, adapter):
        assert await adapter.health_check() is True


class TestM4aIlst:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.m4a_ilst_adapter import M4aIlstAdapter
        return M4aIlstAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "m4a-ilst"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestOpusComment:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.opus_comment_adapter import OpusCommentAdapter
        return OpusCommentAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "opus-comment"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestDocxComment:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.docx_comment_adapter import DocxCommentAdapter
        return DocxCommentAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "docx-comment"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestXlsxComment:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.xlsx_comment_adapter import XlsxCommentAdapter
        return XlsxCommentAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "xlsx-comment"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestPdfXmpStream:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.pdf_xmp_stream_adapter import PdfXmpStreamAdapter
        return PdfXmpStreamAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "pdf-xmp-stream"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1

    @pytest.mark.asyncio
    async def test_pdf_magic(self, adapter, tmp_path):
        import json
        from pathlib import Path
        ref = await adapter.write_chunk(CHUNK_PCHK)
        path = Path(json.loads(ref.location)["path"])
        assert path.read_bytes()[:4] == b"%PDF"


class TestTorrentComment:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.torrent_comment_adapter import TorrentCommentAdapter
        return TorrentCommentAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "torrent-comment"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestNesHeader:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.nes_header_adapter import NesHeaderAdapter
        return NesHeaderAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "nes-header"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1

    @pytest.mark.asyncio
    async def test_ines_magic(self, adapter, tmp_path):
        import json
        from pathlib import Path
        ref = await adapter.write_chunk(CHUNK_PCHK)
        path = Path(json.loads(ref.location)["path"])
        assert path.read_bytes()[:4] == b"NES\x1a"


class TestPostscriptDsc:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.postscript_dsc_adapter import PostscriptDscAdapter
        return PostscriptDscAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "postscript-dsc"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1

    @pytest.mark.asyncio
    async def test_ps_magic(self, adapter, tmp_path):
        import json
        from pathlib import Path
        ref = await adapter.write_chunk(CHUNK_PCHK)
        path = Path(json.loads(ref.location)["path"])
        text = path.read_text(encoding="utf-8")
        assert text.startswith("%!PS-Adobe-3.0")


class TestCssCustomProperty:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.css_custom_property_adapter import CssCustomPropertyAdapter
        return CssCustomPropertyAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "css-custom-property"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestHtmlComment:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.html_comment_adapter import HtmlCommentAdapter
        return HtmlCommentAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "html-comment"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1

    @pytest.mark.asyncio
    async def test_html_structure(self, adapter, tmp_path):
        import json
        from pathlib import Path
        ref = await adapter.write_chunk(CHUNK_PCHK)
        path = Path(json.loads(ref.location)["path"])
        text = path.read_text(encoding="utf-8")
        assert "<!-- picard:" in text
        assert "<!DOCTYPE html>" in text
