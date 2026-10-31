"""Tests for wave 5 comment-in-source and encoding adapters.


import os
pytestmark = pytest.mark.skipif(
    not os.getenv("C_COMMENT_API_TOKEN"),
    reason="C_COMMENT_API_TOKEN not set",
)

All adapters use local file storage -- no credentials needed.
"""

from __future__ import annotations

import pytest
import tempfile
from pathlib import Path

CHUNK = "PCHK:2:wave5test:0:0:2:aGVsbG8="


def tmp() -> str:
    return tempfile.mkdtemp()


async def rt(cls, chunk=CHUNK, **kw) -> str:
    d = tmp()
    a = cls(d, **kw)
    ref = await a.write_chunk(chunk)
    result = await a.read_chunk(ref)
    await a.delete_chunk(ref)
    return result


# ---------------------------------------------------------------------------
# // comment adapters
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_c_comment():
    from picard.adapters.c_comment_adapter import CCommentAdapter
    assert await rt(CCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_cpp_comment():
    from picard.adapters.cpp_comment_adapter import CppCommentAdapter
    assert await rt(CppCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_csharp_comment():
    from picard.adapters.csharp_comment_adapter import CsharpCommentAdapter
    assert await rt(CsharpCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_go_comment():
    from picard.adapters.go_comment_adapter import GoCommentAdapter
    assert await rt(GoCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_javascript_comment():
    from picard.adapters.javascript_comment_adapter import JavascriptCommentAdapter
    assert await rt(JavascriptCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_typescript_comment():
    from picard.adapters.typescript_comment_adapter import TypescriptCommentAdapter
    assert await rt(TypescriptCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_rust_comment():
    from picard.adapters.rust_comment_adapter import RustCommentAdapter
    assert await rt(RustCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_swift_comment():
    from picard.adapters.swift_comment_adapter import SwiftCommentAdapter
    assert await rt(SwiftCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_kotlin_comment():
    from picard.adapters.kotlin_comment_adapter import KotlinCommentAdapter
    assert await rt(KotlinCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_dart_comment():
    from picard.adapters.dart_comment_adapter import DartCommentAdapter
    assert await rt(DartCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_scala_comment():
    from picard.adapters.scala_comment_adapter import ScalaCommentAdapter
    assert await rt(ScalaCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_zig_comment():
    from picard.adapters.zig_comment_adapter import ZigCommentAdapter
    assert await rt(ZigCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_rust_profile():
    from picard.adapters.rust_comment_adapter import RustCommentAdapter
    a = RustCommentAdapter(tmp())
    p = a.profile()
    assert p.name == "rust-comment"
    assert await a.health_check()


# ---------------------------------------------------------------------------
# # comment adapters
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_python_comment():
    from picard.adapters.python_comment_adapter import PythonCommentAdapter
    assert await rt(PythonCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_perl_comment():
    from picard.adapters.perl_comment_adapter import PerlCommentAdapter
    assert await rt(PerlCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_r_comment():
    from picard.adapters.r_comment_adapter import RCommentAdapter
    assert await rt(RCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_elixir_comment():
    from picard.adapters.elixir_comment_adapter import ElixirCommentAdapter
    assert await rt(ElixirCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_julia_comment():
    from picard.adapters.julia_comment_adapter import JuliaCommentAdapter
    assert await rt(JuliaCommentAdapter) == CHUNK


# ---------------------------------------------------------------------------
# -- comment adapters
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_haskell_comment():
    from picard.adapters.haskell_comment_adapter import HaskellCommentAdapter
    assert await rt(HaskellCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_ada_comment():
    from picard.adapters.ada_comment_adapter import AdaCommentAdapter
    assert await rt(AdaCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_vhdl_comment():
    from picard.adapters.vhdl_comment_adapter import VhdlCommentAdapter
    assert await rt(VhdlCommentAdapter) == CHUNK


# ---------------------------------------------------------------------------
# Other comment adapters
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_fortran_comment():
    from picard.adapters.fortran_comment_adapter import FortranCommentAdapter
    assert await rt(FortranCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_erlang_comment():
    from picard.adapters.erlang_comment_adapter import ErlangCommentAdapter
    assert await rt(ErlangCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_lisp_comment():
    from picard.adapters.lisp_comment_adapter import LispCommentAdapter
    assert await rt(LispCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_scheme_comment():
    from picard.adapters.scheme_comment_adapter import SchemeCommentAdapter
    assert await rt(SchemeCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_ocaml_comment():
    from picard.adapters.ocaml_comment_adapter import OcamlCommentAdapter
    assert await rt(OcamlCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_pascal_comment():
    from picard.adapters.pascal_comment_adapter import PascalCommentAdapter
    assert await rt(PascalCommentAdapter) == CHUNK


# ---------------------------------------------------------------------------
# 3D / data format comment adapters
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_obj_comment():
    from picard.adapters.obj_comment_adapter import ObjCommentAdapter
    assert await rt(ObjCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_ply_comment():
    from picard.adapters.ply_comment_adapter import PlyCommentAdapter
    assert await rt(PlyCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_gcode_comment():
    from picard.adapters.gcode_comment_adapter import GcodeCommentAdapter
    assert await rt(GcodeCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_csv_comment():
    from picard.adapters.csv_comment_adapter import CsvCommentAdapter
    assert await rt(CsvCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_ics_comment():
    from picard.adapters.ics_comment_adapter import IcsCommentAdapter
    assert await rt(IcsCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_vcf_comment():
    from picard.adapters.vcf_comment_adapter import VcfCommentAdapter
    assert await rt(VcfCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_gpx_comment():
    from picard.adapters.gpx_comment_adapter import GpxCommentAdapter
    assert await rt(GpxCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_graphviz_comment():
    from picard.adapters.graphviz_comment_adapter import GraphvizCommentAdapter
    assert await rt(GraphvizCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_makefile_comment():
    from picard.adapters.makefile_comment_adapter import MakefileCommentAdapter
    assert await rt(MakefileCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_dockerfile_comment():
    from picard.adapters.dockerfile_comment_adapter import DockerfileCommentAdapter
    assert await rt(DockerfileCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_gitignore_comment():
    from picard.adapters.gitignore_comment_adapter import GitignoreCommentAdapter
    assert await rt(GitignoreCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_proto_comment():
    from picard.adapters.proto_comment_adapter import ProtoCommentAdapter
    assert await rt(ProtoCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_geojson_comment():
    from picard.adapters.geojson_comment_adapter import GeojsonCommentAdapter
    assert await rt(GeojsonCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_stl_comment():
    from picard.adapters.stl_comment_adapter import StlCommentAdapter
    assert await rt(StlCommentAdapter) == CHUNK


@pytest.mark.asyncio
async def test_dxf_comment():
    from picard.adapters.dxf_comment_adapter import DxfCommentAdapter
    assert await rt(DxfCommentAdapter) == CHUNK


# ---------------------------------------------------------------------------
# New encoding adapters
# ---------------------------------------------------------------------------

def test_base58_encode_decode():
    from picard.adapters.base58_file_adapter import _b58enc, _b58dec
    data = b"Hello PICARD 0xDEAD"
    assert _b58dec(_b58enc(data)) == data


@pytest.mark.asyncio
async def test_base58_round_trip():
    from picard.adapters.base58_file_adapter import Base58FileAdapter
    assert await rt(Base58FileAdapter) == CHUNK


def test_ascii85_encode_decode():
    from picard.adapters.ascii85_file_adapter import _a85enc, _a85dec
    data = b"PCHK test data"
    assert _a85dec(_a85enc(data)) == data


@pytest.mark.asyncio
async def test_ascii85_round_trip():
    from picard.adapters.ascii85_file_adapter import Ascii85FileAdapter
    assert await rt(Ascii85FileAdapter) == CHUNK


def test_z85_encode_decode():
    from picard.adapters.z85_file_adapter import _z85enc, _z85dec
    data = b"Hello PICARD!!"  # 14 bytes -> 2 bytes pad to 16
    result = _z85dec(_z85enc(data))
    assert result == data


@pytest.mark.asyncio
async def test_z85_round_trip():
    from picard.adapters.z85_file_adapter import Z85FileAdapter
    assert await rt(Z85FileAdapter) == CHUNK


@pytest.mark.asyncio
async def test_binary_text_round_trip():
    from picard.adapters.binary_text_file_adapter import BinaryTextFileAdapter
    assert await rt(BinaryTextFileAdapter) == CHUNK


@pytest.mark.asyncio
async def test_octal_round_trip():
    from picard.adapters.octal_file_adapter import OctalFileAdapter
    assert await rt(OctalFileAdapter) == CHUNK


@pytest.mark.asyncio
async def test_decimal_round_trip():
    from picard.adapters.decimal_file_adapter import DecimalFileAdapter
    assert await rt(DecimalFileAdapter) == CHUNK


def test_bacon_encode_decode():
    from picard.adapters.bacon_cipher_file_adapter import _enc, _dec
    data = b"HELLO"
    assert _dec(_enc(data)) == data


@pytest.mark.asyncio
async def test_bacon_round_trip():
    from picard.adapters.bacon_cipher_file_adapter import BaconCipherFileAdapter
    assert await rt(BaconCipherFileAdapter) == CHUNK


def test_tap_code_encode_decode():
    from picard.adapters.tap_code_file_adapter import _enc, _dec
    data = b"PICARD"
    assert _dec(_enc(data)) == data


@pytest.mark.asyncio
async def test_tap_round_trip():
    from picard.adapters.tap_code_file_adapter import TapCodeFileAdapter
    assert await rt(TapCodeFileAdapter) == CHUNK


def test_whitespace_encode_decode():
    from picard.adapters.whitespace_file_adapter import _enc, _dec
    data = b"Hello"
    assert _dec(_enc(data)) == data


@pytest.mark.asyncio
async def test_whitespace_round_trip():
    from picard.adapters.whitespace_file_adapter import WhitespaceFileAdapter
    assert await rt(WhitespaceFileAdapter) == CHUNK


# ---------------------------------------------------------------------------
# list_chunks sanity
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_finds_written():
    from picard.adapters.go_comment_adapter import GoCommentAdapter
    d = tmp()
    a = GoCommentAdapter(d)
    ref = await a.write_chunk(CHUNK)
    chunks = await a.list_chunks("wave5test")
    assert len(chunks) >= 1
    await a.delete_chunk(ref)
