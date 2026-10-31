"""Round-trip tests for language/dialect comment stego adapters."""
from __future__ import annotations
import asyncio, os, tempfile, pytest


import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("MSSQL_COMMENT_API_TOKEN"),
    reason="MSSQL_COMMENT_API_TOKEN not set",
)

CHUNK = "PCHK:2:testmanifest001:0:0:1:dGVzdGRhdGE"


def run(coro):
    return asyncio.run(coro)


def make_adapter(cls, tmp_path):
    return cls(storage_dir=str(tmp_path))


# SQL dialect adapters
def test_mssql_comment(tmp_path):
    from picard.adapters.mssql_comment_adapter import MssqlCommentAdapter
    a = make_adapter(MssqlCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_trino_comment(tmp_path):
    from picard.adapters.trino_comment_adapter import TrinoCommentAdapter
    a = make_adapter(TrinoCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_monetdb_comment(tmp_path):
    from picard.adapters.monetdb_comment_adapter import MonetdbCommentAdapter
    a = make_adapter(MonetdbCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_memsql_comment(tmp_path):
    from picard.adapters.memsql_comment_adapter import MemsqlCommentAdapter
    a = make_adapter(MemsqlCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_teradata_comment(tmp_path):
    from picard.adapters.teradata_comment_adapter import TeradataCommentAdapter
    a = make_adapter(TeradataCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Query language adapters
def test_flux_comment(tmp_path):
    from picard.adapters.flux_comment_adapter import FluxCommentAdapter
    a = make_adapter(FluxCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_promql_comment(tmp_path):
    from picard.adapters.promql_comment_adapter import PromqlCommentAdapter
    a = make_adapter(PromqlCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_kusto_comment(tmp_path):
    from picard.adapters.kusto_comment_adapter import KustoCommentAdapter
    a = make_adapter(KustoCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# HDL adapters
def test_systemc_comment(tmp_path):
    from picard.adapters.systemc_comment_adapter import SystemcCommentAdapter
    a = make_adapter(SystemcCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_spinalhdl_comment(tmp_path):
    from picard.adapters.spinalhdl_comment_adapter import SpinalhdlCommentAdapter
    a = make_adapter(SpinalhdlCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_lava_comment(tmp_path):
    from picard.adapters.lava_comment_adapter import LavaCommentAdapter
    a = make_adapter(LavaCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_nmigen_comment(tmp_path):
    from picard.adapters.nmigen_comment_adapter import NmigenCommentAdapter
    a = make_adapter(NmigenCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Proof assistants
def test_hol4_comment(tmp_path):
    from picard.adapters.hol4_comment_adapter import Hol4CommentAdapter
    a = make_adapter(Hol4CommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_nuprl_comment(tmp_path):
    from picard.adapters.nuprl_comment_adapter import NuprlCommentAdapter
    a = make_adapter(NuprlCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_minlog_comment(tmp_path):
    from picard.adapters.minlog_comment_adapter import MinlogCommentAdapter
    a = make_adapter(MinlogCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_alf_comment(tmp_path):
    from picard.adapters.alf_comment_adapter import AlfCommentAdapter
    a = make_adapter(AlfCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_acl2_comment(tmp_path):
    from picard.adapters.acl2_comment_adapter import Acl2CommentAdapter
    a = make_adapter(Acl2CommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Esoteric languages
def test_piet_stego(tmp_path):
    from picard.adapters.piet_stego_adapter import PietStegoAdapter
    a = make_adapter(PietStegoAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_turing_comment(tmp_path):
    from picard.adapters.turing_comment_adapter import TuringCommentAdapter
    a = make_adapter(TuringCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_logo_comment(tmp_path):
    from picard.adapters.logo_comment_adapter import LogoCommentAdapter
    a = make_adapter(LogoCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_unlambda_comment(tmp_path):
    from picard.adapters.unlambda_comment_adapter import UnlambdaCommentAdapter
    a = make_adapter(UnlambdaCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Shell variants
def test_rc_comment(tmp_path):
    from picard.adapters.rc_comment_adapter import RcCommentAdapter
    a = make_adapter(RcCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_es_comment(tmp_path):
    from picard.adapters.es_comment_adapter import EsCommentAdapter
    a = make_adapter(EsCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Config formats
def test_nginx_config_comment(tmp_path):
    from picard.adapters.nginx_config_comment_adapter import NginxConfigCommentAdapter
    a = make_adapter(NginxConfigCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_apache_config_comment(tmp_path):
    from picard.adapters.apache_config_comment_adapter import ApacheConfigCommentAdapter
    a = make_adapter(ApacheConfigCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_postfix_config_comment(tmp_path):
    from picard.adapters.postfix_config_comment_adapter import PostfixConfigCommentAdapter
    a = make_adapter(PostfixConfigCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_named_comment(tmp_path):
    from picard.adapters.named_comment_adapter import NamedCommentAdapter
    a = make_adapter(NamedCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_squid_config_comment(tmp_path):
    from picard.adapters.squid_config_comment_adapter import SquidConfigCommentAdapter
    a = make_adapter(SquidConfigCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_proftpd_comment(tmp_path):
    from picard.adapters.proftpd_comment_adapter import ProftpdCommentAdapter
    a = make_adapter(ProftpdCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_vsftpd_comment(tmp_path):
    from picard.adapters.vsftpd_comment_adapter import VsftpdCommentAdapter
    a = make_adapter(VsftpdCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_redis_config_comment(tmp_path):
    from picard.adapters.redis_config_comment_adapter import RedisConfigCommentAdapter
    a = make_adapter(RedisConfigCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_mysql_cnf_comment(tmp_path):
    from picard.adapters.mysql_cnf_comment_adapter import MysqlCnfCommentAdapter
    a = make_adapter(MysqlCnfCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Scientific DSLs
def test_scilab_comment(tmp_path):
    from picard.adapters.scilab_comment_adapter import ScilabCommentAdapter
    a = make_adapter(ScilabCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_fricas_comment(tmp_path):
    from picard.adapters.fricas_comment_adapter import FricasCommentAdapter
    a = make_adapter(FricasCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_openmath_comment(tmp_path):
    from picard.adapters.openmath_comment_adapter import OpenmathCommentAdapter
    a = make_adapter(OpenmathCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Security/ops DSLs
def test_zeek_comment(tmp_path):
    from picard.adapters.zeek_comment_adapter import ZeekCommentAdapter
    a = make_adapter(ZeekCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_suricata_comment(tmp_path):
    from picard.adapters.suricata_comment_adapter import SuricataCommentAdapter
    a = make_adapter(SuricataCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_yara_comment(tmp_path):
    from picard.adapters.yara_comment_adapter import YaraCommentAdapter
    a = make_adapter(YaraCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_sigma_comment(tmp_path):
    from picard.adapters.sigma_comment_adapter import SigmaCommentAdapter
    a = make_adapter(SigmaCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_kql_sentinel_comment(tmp_path):
    from picard.adapters.kql_sentinel_comment_adapter import KqlSentinelCommentAdapter
    a = make_adapter(KqlSentinelCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# DevOps config adapters
def test_caddyfile_comment(tmp_path):
    from picard.adapters.caddyfile_comment_adapter import CaddyfileCommentAdapter
    a = make_adapter(CaddyfileCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_traefik_comment(tmp_path):
    from picard.adapters.traefik_comment_adapter import TraefikCommentAdapter
    a = make_adapter(TraefikCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_helmfile_comment(tmp_path):
    from picard.adapters.helmfile_comment_adapter import HelmfileCommentAdapter
    a = make_adapter(HelmfileCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_earthfile_comment(tmp_path):
    from picard.adapters.earthfile_comment_adapter import EarthfileCommentAdapter
    a = make_adapter(EarthfileCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_tiltfile_comment(tmp_path):
    from picard.adapters.tiltfile_comment_adapter import TiltfileCommentAdapter
    a = make_adapter(TiltfileCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Build systems
def test_bazel_comment(tmp_path):
    from picard.adapters.bazel_comment_adapter import BazelCommentAdapter
    a = make_adapter(BazelCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_please_comment(tmp_path):
    from picard.adapters.please_comment_adapter import PleaseCommentAdapter
    a = make_adapter(PleaseCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Formal specification
def test_tla_comment(tmp_path):
    from picard.adapters.tla_comment_adapter import TlaCommentAdapter
    a = make_adapter(TlaCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_z_notation_comment(tmp_path):
    from picard.adapters.z_notation_comment_adapter import ZNotationCommentAdapter
    a = make_adapter(ZNotationCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Game scripting
def test_gdscript_comment(tmp_path):
    from picard.adapters.gdscript_comment_adapter import GdscriptCommentAdapter
    a = make_adapter(GdscriptCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_unrealscript_comment(tmp_path):
    from picard.adapters.unrealscript_comment_adapter import UnrealscriptCommentAdapter
    a = make_adapter(UnrealscriptCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_papyrus_comment(tmp_path):
    from picard.adapters.papyrus_comment_adapter import PapyrusCommentAdapter
    a = make_adapter(PapyrusCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_lsl_comment(tmp_path):
    from picard.adapters.lsl_comment_adapter import LslCommentAdapter
    a = make_adapter(LslCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


# Config/data languages
def test_koto_comment(tmp_path):
    from picard.adapters.koto_comment_adapter import KotoCommentAdapter
    a = make_adapter(KotoCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_wisp_comment(tmp_path):
    from picard.adapters.wisp_comment_adapter import WispCommentAdapter
    a = make_adapter(WispCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))


def test_hare_comment(tmp_path):
    from picard.adapters.hare_comment_adapter import HareCommentAdapter
    a = make_adapter(HareCommentAdapter, tmp_path)
    ref = run(a.write_chunk(CHUNK))
    assert run(a.read_chunk(ref)) == CHUNK
    assert run(a.delete_chunk(ref))
