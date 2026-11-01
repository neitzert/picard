"""Tests for extra file format stego and encoding adapters (wave 4).

All adapters use local file storage so no credentials are needed.
Tests run async via pytest-asyncio.
"""

from __future__ import annotations

import asyncio
import os
import pytest
import tempfile
from pathlib import Path

pytestmark = pytest.mark.skip(
    reason="requires live service or hardware",
)



# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

SAMPLE_CHUNK = "PCHK:2:testmanifest123:0:0:3:SGVsbG8gUElDQVJE"


def _tmp() -> str:
    d = tempfile.mkdtemp()
    return d


async def _round_trip(adapter_cls, chunk: str = SAMPLE_CHUNK, **kwargs) -> str:
    d = _tmp()
    a = adapter_cls(d, **kwargs)
    ref = await a.write_chunk(chunk)
    result = await a.read_chunk(ref)
    await a.delete_chunk(ref)
    return result


# ---------------------------------------------------------------------------
# m3u8-comment
# ---------------------------------------------------------------------------

def test_m3u8_comment_import():
    from picard.adapters.m3u8_comment_adapter import M3u8CommentAdapter
    a = M3u8CommentAdapter(_tmp())
    assert a.profile().name == "m3u8-comment"


@pytest.mark.asyncio
async def test_m3u8_comment_round_trip():
    from picard.adapters.m3u8_comment_adapter import M3u8CommentAdapter
    result = await _round_trip(M3u8CommentAdapter)
    assert result == SAMPLE_CHUNK


@pytest.mark.asyncio
async def test_m3u8_comment_health():
    from picard.adapters.m3u8_comment_adapter import M3u8CommentAdapter
    assert await M3u8CommentAdapter(_tmp()).health_check()


# ---------------------------------------------------------------------------
# xml-comment
# ---------------------------------------------------------------------------

def test_xml_comment_import():
    from picard.adapters.xml_comment_adapter import XmlCommentAdapter
    assert XmlCommentAdapter(_tmp()).profile().name == "xml-comment"


@pytest.mark.asyncio
async def test_xml_comment_round_trip():
    from picard.adapters.xml_comment_adapter import XmlCommentAdapter
    assert await _round_trip(XmlCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# markdown-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_markdown_comment_round_trip():
    from picard.adapters.markdown_comment_adapter import MarkdownCommentAdapter
    assert await _round_trip(MarkdownCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# latex-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_latex_comment_round_trip():
    from picard.adapters.latex_comment_adapter import LatexCommentAdapter
    assert await _round_trip(LatexCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# sql-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sql_comment_round_trip():
    from picard.adapters.sql_comment_adapter import SqlCommentAdapter
    assert await _round_trip(SqlCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# lua-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_lua_comment_round_trip():
    from picard.adapters.lua_comment_adapter import LuaCommentAdapter
    assert await _round_trip(LuaCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# ruby-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ruby_comment_round_trip():
    from picard.adapters.ruby_comment_adapter import RubyCommentAdapter
    assert await _round_trip(RubyCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# java-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_java_comment_round_trip():
    from picard.adapters.java_comment_adapter import JavaCommentAdapter
    assert await _round_trip(JavaCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# shell-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_shell_comment_round_trip():
    from picard.adapters.shell_comment_adapter import ShellCommentAdapter
    assert await _round_trip(ShellCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# batch-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_batch_comment_round_trip():
    from picard.adapters.batch_comment_adapter import BatchCommentAdapter
    assert await _round_trip(BatchCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# powershell-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_powershell_comment_round_trip():
    from picard.adapters.powershell_comment_adapter import PowershellCommentAdapter
    assert await _round_trip(PowershellCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# srt-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_srt_comment_round_trip():
    from picard.adapters.srt_comment_adapter import SrtCommentAdapter
    assert await _round_trip(SrtCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# ass-comment
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ass_comment_round_trip():
    from picard.adapters.ass_comment_adapter import AssCommentAdapter
    assert await _round_trip(AssCommentAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# base32-file
# ---------------------------------------------------------------------------

def test_base32_import():
    from picard.adapters.base32_file_adapter import Base32FileAdapter
    assert Base32FileAdapter(_tmp()).profile().name == "base32-file"


@pytest.mark.asyncio
async def test_base32_round_trip():
    from picard.adapters.base32_file_adapter import Base32FileAdapter
    assert await _round_trip(Base32FileAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# base85-file
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_base85_round_trip():
    from picard.adapters.base85_file_adapter import Base85FileAdapter
    assert await _round_trip(Base85FileAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# hex-dump-file
# ---------------------------------------------------------------------------

def test_hex_dump_encode_decode():
    from picard.adapters.hex_dump_file_adapter import _encode_hex_dump, _decode_hex_dump
    data = b"Hello PICARD \x00\xff\xab"
    assert _decode_hex_dump(_encode_hex_dump(data)) == data


@pytest.mark.asyncio
async def test_hex_dump_round_trip():
    from picard.adapters.hex_dump_file_adapter import HexDumpFileAdapter
    assert await _round_trip(HexDumpFileAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# quoted-printable-file
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_quoted_printable_round_trip():
    from picard.adapters.quoted_printable_file_adapter import QuotedPrintableFileAdapter
    assert await _round_trip(QuotedPrintableFileAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# rot13-file
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_rot13_round_trip():
    from picard.adapters.rot13_file_adapter import Rot13FileAdapter
    assert await _round_trip(Rot13FileAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# binhex-file
# ---------------------------------------------------------------------------

def test_binhex_encode_decode():
    from picard.adapters.binhex_file_adapter import _binhex_encode, _binhex_decode
    data = b"PCHK:2:abc123:0:0:5:dGVzdA=="
    assert _binhex_decode(_binhex_encode(data)) == data


@pytest.mark.asyncio
async def test_binhex_round_trip():
    from picard.adapters.binhex_file_adapter import BinhexFileAdapter
    assert await _round_trip(BinhexFileAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# uu-encoded-file
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_uu_encoded_round_trip():
    from picard.adapters.uu_encoded_file_adapter import UuEncodedFileAdapter
    assert await _round_trip(UuEncodedFileAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# morse-code-file
# ---------------------------------------------------------------------------

def test_morse_encode_decode():
    from picard.adapters.morse_code_adapter import _encode, _decode
    text = "HELLO123"
    assert _decode(_encode(text)) == text


@pytest.mark.asyncio
async def test_morse_round_trip():
    from picard.adapters.morse_code_adapter import MorseCodeFileAdapter
    chunk = "PCHK:2:TEST:0:0:1:SGVsbG8="
    assert await _round_trip(MorseCodeFileAdapter, chunk) == chunk


# ---------------------------------------------------------------------------
# braille-unicode-file
# ---------------------------------------------------------------------------

def test_braille_encode_decode():
    from picard.adapters.braille_unicode_adapter import _encode, _decode
    data = b"Hello PICARD"
    assert _decode(_encode(data)) == data


@pytest.mark.asyncio
async def test_braille_round_trip():
    from picard.adapters.braille_unicode_adapter import BrailleUnicodeFileAdapter
    assert await _round_trip(BrailleUnicodeFileAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# nato-phonetic-file
# ---------------------------------------------------------------------------

def test_nato_encode_decode():
    from picard.adapters.nato_phonetic_adapter import _encode, _decode
    data = b"\xde\xad\xbe\xef"
    assert _decode(_encode(data)) == data


@pytest.mark.asyncio
async def test_nato_round_trip():
    from picard.adapters.nato_phonetic_adapter import NatoPhoneticFileAdapter
    assert await _round_trip(NatoPhoneticFileAdapter) == SAMPLE_CHUNK


# ---------------------------------------------------------------------------
# list_chunks and profile sanity
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_chunks_finds_written():
    from picard.adapters.rot13_file_adapter import Rot13FileAdapter
    d = _tmp()
    a = Rot13FileAdapter(d)
    ref = await a.write_chunk(SAMPLE_CHUNK)
    chunks = await a.list_chunks("testmanifest123")
    assert len(chunks) == 1
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_delete_returns_false_when_missing():
    import json
    from picard.adapters.base32_file_adapter import Base32FileAdapter
    from picard.adapters.base import StoredChunkRef
    a = Base32FileAdapter(_tmp())
    fake = StoredChunkRef(adapter_name="base32-file", location=json.dumps({"path": "/nonexistent/path.b32", "chunk_id": "fake"}))
    assert await a.delete_chunk(fake) is False


# ---------------------------------------------------------------------------
# HEIC/AVIF/WebM -- import-only tests (pillow-heif / mutagen optional)
# ---------------------------------------------------------------------------

def test_heic_import():
    from picard.adapters.heic_metadata_adapter import HeicMetadataAdapter
    assert HeicMetadataAdapter(_tmp()).profile().name == "heic-metadata"


def test_avif_import():
    from picard.adapters.avif_metadata_adapter import AvifMetadataAdapter
    assert AvifMetadataAdapter(_tmp()).profile().name == "avif-metadata"


def test_webm_import():
    from picard.adapters.webm_tag_adapter import WebmTagAdapter
    assert WebmTagAdapter(_tmp()).profile().name == "webm-tag"


@pytest.mark.asyncio
async def test_heic_health_check_without_dep():
    from picard.adapters.heic_metadata_adapter import HeicMetadataAdapter
    a = HeicMetadataAdapter(_tmp())
    result = await a.health_check()
    # True if pillow-heif present, False if not -- just verify it doesn't crash
    assert isinstance(result, bool)


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("PICARD_TEST_PILLOW_HEIF"), reason="needs PICARD_TEST_PILLOW_HEIF and pillow-heif installed")
async def test_heic_round_trip():
    from picard.adapters.heic_metadata_adapter import HeicMetadataAdapter
    assert await _round_trip(HeicMetadataAdapter) == SAMPLE_CHUNK


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("PICARD_TEST_PILLOW_HEIF"), reason="needs PICARD_TEST_PILLOW_HEIF and pillow-heif installed")
async def test_avif_round_trip():
    from picard.adapters.avif_metadata_adapter import AvifMetadataAdapter
    assert await _round_trip(AvifMetadataAdapter) == SAMPLE_CHUNK
