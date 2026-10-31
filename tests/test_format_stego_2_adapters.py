"""Tests for format stego batch 2 adapters (no credentials required)."""
from __future__ import annotations

import asyncio
import pytest

CHUNK = "PCHK:2:manifest-test:0:0:1:dGVzdA"


# ---------------------------------------------------------------------------
# SVG comment
# ---------------------------------------------------------------------------

@pytest.fixture
def svg_adapter():
    from picard.adapters.svg_comment_adapter import SvgCommentAdapter
    return SvgCommentAdapter()


def test_svg_profile(svg_adapter):
    p = svg_adapter.profile()
    assert p.name == "svg-comment"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_svg_write_read_delete(svg_adapter):
    ref = await svg_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "svg-comment"
    chunk = await svg_adapter.read_chunk(ref)
    assert chunk == CHUNK
    refs = await svg_adapter.list_chunks("manifest-test")
    assert any(r.location == ref.location for r in refs)
    assert await svg_adapter.delete_chunk(ref)
    assert await svg_adapter.health_check()


# ---------------------------------------------------------------------------
# YAML comment
# ---------------------------------------------------------------------------

@pytest.fixture
def yaml_adapter():
    from picard.adapters.yaml_comment_adapter import YamlCommentAdapter
    return YamlCommentAdapter()


def test_yaml_profile(yaml_adapter):
    assert yaml_adapter.profile().name == "yaml-comment"


@pytest.mark.asyncio
async def test_yaml_write_read_delete(yaml_adapter):
    ref = await yaml_adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "yaml-comment"
    chunk = await yaml_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await yaml_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# TOML comment
# ---------------------------------------------------------------------------

@pytest.fixture
def toml_adapter():
    from picard.adapters.toml_comment_adapter import TomlCommentAdapter
    return TomlCommentAdapter()


def test_toml_profile(toml_adapter):
    assert toml_adapter.profile().name == "toml-comment"


@pytest.mark.asyncio
async def test_toml_write_read_delete(toml_adapter):
    ref = await toml_adapter.write_chunk(CHUNK)
    chunk = await toml_adapter.read_chunk(ref)
    assert chunk == CHUNK
    refs = await toml_adapter.list_chunks("manifest-test")
    assert len(refs) >= 1
    assert await toml_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# JSON hidden field
# ---------------------------------------------------------------------------

@pytest.fixture
def json_adapter():
    from picard.adapters.json_hidden_field_adapter import JsonHiddenFieldAdapter
    return JsonHiddenFieldAdapter()


def test_json_profile(json_adapter):
    assert json_adapter.profile().name == "json-hidden-field"


@pytest.mark.asyncio
async def test_json_write_read_delete(json_adapter):
    ref = await json_adapter.write_chunk(CHUNK)
    chunk = await json_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await json_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# INI comment
# ---------------------------------------------------------------------------

@pytest.fixture
def ini_adapter():
    from picard.adapters.ini_comment_adapter import IniCommentAdapter
    return IniCommentAdapter()


def test_ini_profile(ini_adapter):
    assert ini_adapter.profile().name == "ini-comment"


@pytest.mark.asyncio
async def test_ini_write_read_delete(ini_adapter):
    ref = await ini_adapter.write_chunk(CHUNK)
    chunk = await ini_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await ini_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Bencode
# ---------------------------------------------------------------------------

@pytest.fixture
def bencode_adapter():
    from picard.adapters.bencode_comment_adapter import BencodeCommentAdapter
    return BencodeCommentAdapter()


def test_bencode_profile(bencode_adapter):
    assert bencode_adapter.profile().name == "bencode-comment"


@pytest.mark.asyncio
async def test_bencode_write_read_delete(bencode_adapter):
    ref = await bencode_adapter.write_chunk(CHUNK)
    chunk = await bencode_adapter.read_chunk(ref)
    assert chunk == CHUNK
    refs = await bencode_adapter.list_chunks("manifest-test")
    assert len(refs) >= 1
    assert await bencode_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# UUencode
# ---------------------------------------------------------------------------

@pytest.fixture
def uu_adapter():
    from picard.adapters.uuencode_adapter import UuencodeAdapter
    return UuencodeAdapter()


def test_uu_profile(uu_adapter):
    assert uu_adapter.profile().name == "uuencode"


@pytest.mark.asyncio
async def test_uu_write_read_delete(uu_adapter):
    ref = await uu_adapter.write_chunk(CHUNK)
    chunk = await uu_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await uu_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Quoted-Printable
# ---------------------------------------------------------------------------

@pytest.fixture
def qp_adapter():
    from picard.adapters.quoted_printable_adapter import QuotedPrintableAdapter
    return QuotedPrintableAdapter()


def test_qp_profile(qp_adapter):
    assert qp_adapter.profile().name == "quoted-printable"


@pytest.mark.asyncio
async def test_qp_write_read_delete(qp_adapter):
    ref = await qp_adapter.write_chunk(CHUNK)
    chunk = await qp_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await qp_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Base32 file
# ---------------------------------------------------------------------------

@pytest.fixture
def b32_adapter():
    from picard.adapters.base32_file_adapter import Base32FileAdapter
    return Base32FileAdapter()


def test_b32_profile(b32_adapter):
    assert b32_adapter.profile().name == "base32-file"


@pytest.mark.asyncio
async def test_b32_write_read_delete(b32_adapter):
    ref = await b32_adapter.write_chunk(CHUNK)
    chunk = await b32_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await b32_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# Intel HEX dump
# ---------------------------------------------------------------------------

@pytest.fixture
def hex_adapter():
    from picard.adapters.hex_dump_adapter import HexDumpAdapter
    return HexDumpAdapter()


def test_hex_profile(hex_adapter):
    assert hex_adapter.profile().name == "hex-dump"


@pytest.mark.asyncio
async def test_hex_write_read_delete(hex_adapter):
    ref = await hex_adapter.write_chunk(CHUNK)
    chunk = await hex_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await hex_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# SRT subtitle
# ---------------------------------------------------------------------------

@pytest.fixture
def srt_adapter():
    from picard.adapters.srt_subtitle_adapter import SrtSubtitleAdapter
    return SrtSubtitleAdapter()


def test_srt_profile(srt_adapter):
    assert srt_adapter.profile().name == "srt-subtitle"


@pytest.mark.asyncio
async def test_srt_write_read_delete(srt_adapter):
    ref = await srt_adapter.write_chunk(CHUNK)
    chunk = await srt_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await srt_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# WebVTT subtitle
# ---------------------------------------------------------------------------

@pytest.fixture
def vtt_adapter():
    from picard.adapters.vtt_subtitle_adapter import VttSubtitleAdapter
    return VttSubtitleAdapter()


def test_vtt_profile(vtt_adapter):
    assert vtt_adapter.profile().name == "vtt-subtitle"


@pytest.mark.asyncio
async def test_vtt_write_read_delete(vtt_adapter):
    ref = await vtt_adapter.write_chunk(CHUNK)
    chunk = await vtt_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await vtt_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# XML processing instruction
# ---------------------------------------------------------------------------

@pytest.fixture
def xmlpi_adapter():
    from picard.adapters.xml_processing_instruction_adapter import XmlProcessingInstructionAdapter
    return XmlProcessingInstructionAdapter()


def test_xmlpi_profile(xmlpi_adapter):
    assert xmlpi_adapter.profile().name == "xml-pi"


@pytest.mark.asyncio
async def test_xmlpi_write_read_delete(xmlpi_adapter):
    ref = await xmlpi_adapter.write_chunk(CHUNK)
    chunk = await xmlpi_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await xmlpi_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# EPUB metadata
# ---------------------------------------------------------------------------

@pytest.fixture
def epub_adapter():
    from picard.adapters.epub_metadata_adapter import EpubMetadataAdapter
    return EpubMetadataAdapter()


def test_epub_profile(epub_adapter):
    assert epub_adapter.profile().name == "epub-metadata"


@pytest.mark.asyncio
async def test_epub_write_read_delete(epub_adapter):
    ref = await epub_adapter.write_chunk(CHUNK)
    chunk = await epub_adapter.read_chunk(ref)
    assert chunk == CHUNK
    refs = await epub_adapter.list_chunks("manifest-test")
    assert len(refs) >= 1
    assert await epub_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# WAV RIFF chunk
# ---------------------------------------------------------------------------

@pytest.fixture
def wav_adapter():
    from picard.adapters.wav_chunk_adapter import WavChunkAdapter
    return WavChunkAdapter()


def test_wav_profile(wav_adapter):
    assert wav_adapter.profile().name == "wav-chunk"


@pytest.mark.asyncio
async def test_wav_write_read_delete(wav_adapter):
    ref = await wav_adapter.write_chunk(CHUNK)
    chunk = await wav_adapter.read_chunk(ref)
    assert chunk == CHUNK
    refs = await wav_adapter.list_chunks("manifest-test")
    assert len(refs) >= 1
    assert await wav_adapter.delete_chunk(ref)


# ---------------------------------------------------------------------------
# WebP EXIF (requires Pillow + piexif -- skip if not installed)
# ---------------------------------------------------------------------------

@pytest.fixture
def webp_adapter():
    try:
        import piexif
        from PIL import Image
    except ImportError:
        pytest.skip("Pillow or piexif not installed")
    from picard.adapters.webp_exif_adapter import WebpExifAdapter
    return WebpExifAdapter()


def test_webp_profile(webp_adapter):
    assert webp_adapter.profile().name == "webp-exif"


@pytest.mark.asyncio
async def test_webp_write_read_delete(webp_adapter):
    ref = await webp_adapter.write_chunk(CHUNK)
    chunk = await webp_adapter.read_chunk(ref)
    assert chunk == CHUNK
    assert await webp_adapter.delete_chunk(ref)
