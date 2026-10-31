"""Tests for the 25 new file-format steganography adapters (0.5.0 batch)."""

from __future__ import annotations

import asyncio
import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

CHUNK_PCHK = "PCHK:1:testmanifest:0:0:3:dGVzdA=="
CHUNK_LONG = "PCHK:2:testmanifest:0:1:3:" + "x" * 400
CHUNK_OPAQUE = "opaque-no-pchk-header"


def _adapter_round_trip(adapter_cls, tmp_path, extra_kwargs=None):
    """Construct an adapter and run a basic round-trip."""
    kwargs = {"output_dir": tmp_path, **(extra_kwargs or {})}
    return adapter_cls(**kwargs)


# ---------------------------------------------------------------------------
# Image format adapters
# ---------------------------------------------------------------------------


class TestJpegCom:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.jpeg_com_adapter import JpegComAdapter
        return JpegComAdapter(tmp_path)

    def test_profile(self, adapter):
        p = adapter.profile()
        assert p.name == "jpeg-com"
        assert p.persistent is True

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.startswith("jpegcom://")
        assert ref.location.endswith(".jpg")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_round_trip_opaque(self, adapter):
        ref = await adapter.write_chunk(CHUNK_OPAQUE)
        assert await adapter.read_chunk(ref) == CHUNK_OPAQUE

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

    @pytest.mark.asyncio
    async def test_capacity(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        cap = await adapter.capacity()
        assert cap["chunk_count"] == 1
        assert cap["used_bytes"] > 0

    @pytest.mark.asyncio
    async def test_jpeg_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("jpegcom://")).read_bytes()
        assert data[:2] == b"\xff\xd8"


class TestPngChunk:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.png_chunk_adapter import PngChunkAdapter
        return PngChunkAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "png-chunk"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".png")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_png_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("pngchunk://")).read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        refs = await adapter.list_chunks("testmanifest")
        assert len(refs) == 1

    @pytest.mark.asyncio
    async def test_health(self, adapter):
        assert await adapter.health_check() is True


class TestGifAppExt:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.gif_appext_adapter import GifAppExtAdapter
        return GifAppExtAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "gif-appext"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".gif")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_gif_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("gifapp://")).read_bytes()
        assert data[:6] == b"GIF89a"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestSvgComment:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.svg_comment_adapter import SvgCommentAdapter
        return SvgCommentAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "svg-comment"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".svg")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_svg_contains_xml(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        text = Path(ref.location.removeprefix("svgcmt://")).read_text("utf-8")
        assert "<svg" in text
        assert "PICARD:" in text

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestWebpXmp:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.webp_xmp_adapter import WebpXmpAdapter
        return WebpXmpAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "webp-xmp"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".webp")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_riff_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("webpxmp://")).read_bytes()
        assert data[:4] == b"RIFF"
        assert data[8:12] == b"WEBP"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestIcoReserved:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.ico_reserved_adapter import IcoReservedAdapter
        return IcoReservedAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "ico-reserved"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".ico")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestBmpReserved:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.bmp_reserved_adapter import BmpReservedAdapter
        return BmpReservedAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "bmp-reserved"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".bmp")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_bmp_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("bmpres://")).read_bytes()
        assert data[:2] == b"BM"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


# ---------------------------------------------------------------------------
# Audio format adapters
# ---------------------------------------------------------------------------


class TestWavSmpl:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.wav_smpl_adapter import WavSmplAdapter
        return WavSmplAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "wav-smpl"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".wav")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_wav_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("wavsmpl://")).read_bytes()
        assert data[:4] == b"RIFF"
        assert data[8:12] == b"WAVE"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestWavBext:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.wav_bext_adapter import WavBextAdapter
        return WavBextAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "wav-bext"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".wav")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_bext_present(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("wavbext://")).read_bytes()
        assert b"bext" in data

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestMidiSysex:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.midi_sysex_adapter import MidiSysexAdapter
        return MidiSysexAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "midi-sysex"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".mid")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_midi_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("midisyx://")).read_bytes()
        assert data[:4] == b"MThd"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestFlacVorbis:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.flac_vorbis_adapter import FlacVorbisAdapter
        return FlacVorbisAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "flac-vorbis"

    @pytest.mark.asyncio
    async def test_health_no_mutagen(self, adapter, monkeypatch):
        import sys
        monkeypatch.setitem(sys.modules, "mutagen", None)
        monkeypatch.setitem(sys.modules, "mutagen.flac", None)
        assert await adapter.health_check() is False

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        pytest.importorskip("mutagen")
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".flac")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        pytest.importorskip("mutagen")
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True


class TestOggVorbis:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.ogg_vorbis_adapter import OggVorbisAdapter
        return OggVorbisAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "ogg-vorbis"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        pytest.importorskip("mutagen")
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".ogg")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        pytest.importorskip("mutagen")
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True


# ---------------------------------------------------------------------------
# Video format adapters
# ---------------------------------------------------------------------------


class TestMp4Udta:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.mp4_udta_adapter import Mp4UdtaAdapter
        return Mp4UdtaAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "mp4-udta"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".mp4")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_ftyp_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("mp4udta://")).read_bytes()
        assert b"ftyp" in data[:20]

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestAviJunk:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.avi_junk_adapter import AviJunkAdapter
        return AviJunkAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "avi-junk"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".avi")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_riff_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("avijunk://")).read_bytes()
        assert data[:4] == b"RIFF"
        assert data[8:12] == b"AVI "

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestMkvTag:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.mkv_tag_adapter import MkvTagAdapter
        return MkvTagAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "mkv-tag"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".mkv")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_ebml_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("mkvtag://")).read_bytes()
        assert data[:4] == b"\x1a\x45\xdf\xa3"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


# ---------------------------------------------------------------------------
# Document format adapters
# ---------------------------------------------------------------------------


class TestDocxCustomXml:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.docx_custom_xml_adapter import DocxCustomXmlAdapter
        return DocxCustomXmlAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "docx-custom-xml"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".docx")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_is_zip(self, adapter, tmp_path):
        import zipfile
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        assert zipfile.is_zipfile(ref.location.removeprefix("docxxml://"))

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestPptxNotes:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.pptx_notes_adapter import PptxNotesAdapter
        return PptxNotesAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "pptx-notes"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".pptx")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestOdtMeta:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.odt_meta_adapter import OdtMetaAdapter
        return OdtMetaAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "odt-meta"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".odt")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestEpubMeta:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.epub_meta_adapter import EpubMetaAdapter
        return EpubMetaAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "epub-meta"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".epub")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


# ---------------------------------------------------------------------------
# Binary / executable format adapters
# ---------------------------------------------------------------------------


class TestWasmCustomSection:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.wasm_custom_section_adapter import WasmCustomSectionAdapter
        return WasmCustomSectionAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "wasm-custom-section"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".wasm")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_wasm_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("wasm-custom-section://")).read_bytes()
        assert data[:4] == b"\x00asm"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestElfNote:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.elf_note_adapter import ElfNoteAdapter
        return ElfNoteAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "elf-note"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".elf")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_elf_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("elfnote://")).read_bytes()
        assert data[:4] == b"\x7fELF"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestPeOverlay:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.pe_overlay_adapter import PeOverlayAdapter
        return PeOverlayAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "pe-overlay"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".exe")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_pe_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("peovly://")).read_bytes()
        assert data[:2] == b"MZ"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestFontNameRecord:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.font_name_record_adapter import FontNameRecordAdapter
        return FontNameRecordAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "font-name-record"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".otf")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


# ---------------------------------------------------------------------------
# Archive format adapters
# ---------------------------------------------------------------------------


class TestZipExtra:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.zip_extra_adapter import ZipExtraAdapter
        return ZipExtraAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "zip-extra"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".zip")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_zip_magic(self, adapter, tmp_path):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        from pathlib import Path
        data = Path(ref.location.removeprefix("zipxtra://")).read_bytes()
        assert data[:4] == b"PK\x03\x04"

    @pytest.mark.asyncio
    async def test_delete(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert await adapter.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list_chunks(self, adapter):
        await adapter.write_chunk(CHUNK_PCHK)
        assert len(await adapter.list_chunks("testmanifest")) == 1


class TestTarPax:
    @pytest.fixture
    def adapter(self, tmp_path):
        from picard.adapters.tar_pax_adapter import TarPaxAdapter
        return TarPaxAdapter(tmp_path)

    def test_profile(self, adapter):
        assert adapter.profile().name == "tar-pax"

    @pytest.mark.asyncio
    async def test_round_trip(self, adapter):
        ref = await adapter.write_chunk(CHUNK_PCHK)
        assert ref.location.endswith(".tar")
        assert await adapter.read_chunk(ref) == CHUNK_PCHK

    @pytest.mark.asyncio
    async def test_round_trip_long(self, adapter):
        ref = await adapter.write_chunk(CHUNK_LONG)
        assert await adapter.read_chunk(ref) == CHUNK_LONG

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
