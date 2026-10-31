"""Tests for file format deep-cut adapters (wave 16): codec, font, game, CAD, GIS."""
from __future__ import annotations
import json
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("H265_SEI_API_TOKEN"),
    reason="H265_SEI_API_TOKEN not set",
)

CHUNK = "PCHK:2:mftest:0:0:1:dGVzdGNodW5r"


def make_adapter(cls, tmp_path):
    return cls(storage_dir=str(tmp_path))


# -- codec/audio adapters --

def test_h265_sei_roundtrip(tmp_path):
    from picard.adapters.h265_sei_adapter import H265SeiAdapter
    a = make_adapter(H265SeiAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_mp3_id3v2_priv_roundtrip(tmp_path):
    from picard.adapters.mp3_id3v2_priv_adapter import Mp3Id3v2PrivAdapter
    a = make_adapter(Mp3Id3v2PrivAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_opus_padding_roundtrip(tmp_path):
    from picard.adapters.opus_padding_adapter import OpusPaddingAdapter
    a = make_adapter(OpusPaddingAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_vorbis_comment_extra_roundtrip(tmp_path):
    from picard.adapters.vorbis_comment_extra_adapter import VorbisCommentExtraAdapter
    a = make_adapter(VorbisCommentExtraAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


# -- font adapters --

def test_ttf_name_license_roundtrip(tmp_path):
    from picard.adapters.ttf_name_license_adapter import TtfNameLicenseAdapter
    a = make_adapter(TtfNameLicenseAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_ttf_name_manufacturer_roundtrip(tmp_path):
    from picard.adapters.ttf_name_manufacturer_adapter import TtfNameManufacturerAdapter
    a = make_adapter(TtfNameManufacturerAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_ttf_name_designer_roundtrip(tmp_path):
    from picard.adapters.ttf_name_designer_adapter import TtfNameDesignerAdapter
    a = make_adapter(TtfNameDesignerAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_ttf_os2_vendor_roundtrip(tmp_path):
    from picard.adapters.ttf_os2_vendor_adapter import TtfOs2VendorAdapter
    a = make_adapter(TtfOs2VendorAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk("PCHK"))
    assert asyncio.run(a.read_chunk(ref)) == "PCHK"
    assert asyncio.run(a.delete_chunk(ref))


def test_woff_metadata_roundtrip(tmp_path):
    from picard.adapters.woff_metadata_adapter import WoffMetadataAdapter
    a = make_adapter(WoffMetadataAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_bdf_comment_roundtrip(tmp_path):
    from picard.adapters.bdf_comment_adapter import BdfCommentAdapter
    a = make_adapter(BdfCommentAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_psf2_description_roundtrip(tmp_path):
    from picard.adapters.psf2_description_adapter import Psf2DescriptionAdapter
    a = make_adapter(Psf2DescriptionAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_pcf_notice_roundtrip(tmp_path):
    from picard.adapters.pcf_notice_adapter import PcfNoticeAdapter
    a = make_adapter(PcfNoticeAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


# -- game format adapters --

def test_doom_wad_lump_roundtrip(tmp_path):
    from picard.adapters.doom_wad_lump_adapter import DoomWadLumpAdapter
    a = make_adapter(DoomWadLumpAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_quake_pak_comment_roundtrip(tmp_path):
    from picard.adapters.quake_pak_comment_adapter import QuakePakCommentAdapter
    a = make_adapter(QuakePakCommentAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_source_vpk_comment_roundtrip(tmp_path):
    from picard.adapters.source_vpk_comment_adapter import SourceVpkCommentAdapter
    a = make_adapter(SourceVpkCommentAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_unity_meta_roundtrip(tmp_path):
    from picard.adapters.unity_meta_guid_adapter import UnityMetaAdapter
    a = make_adapter(UnityMetaAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_minecraft_nbt_name_roundtrip(tmp_path):
    from picard.adapters.minecraft_nbt_name_adapter import MinecraftNbtNameAdapter
    a = make_adapter(MinecraftNbtNameAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_minecraft_book_roundtrip(tmp_path):
    from picard.adapters.minecraft_book_adapter import MinecraftBookAdapter
    a = make_adapter(MinecraftBookAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_gba_rom_title_roundtrip(tmp_path):
    from picard.adapters.gba_rom_title_adapter import GbaRomTitleAdapter
    a = make_adapter(GbaRomTitleAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk("PCHK:2:mfx"))
    assert asyncio.run(a.read_chunk(ref)) == "PCHK:2:mfx"
    assert asyncio.run(a.delete_chunk(ref))


def test_nes_prg_comment_roundtrip(tmp_path):
    from picard.adapters.nes_prg_comment_adapter import NesPrgCommentAdapter
    a = make_adapter(NesPrgCommentAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_snes_rom_name_roundtrip(tmp_path):
    from picard.adapters.snes_rom_name_adapter import SnesRomNameAdapter
    a = make_adapter(SnesRomNameAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_gameboy_rom_title_roundtrip(tmp_path):
    from picard.adapters.gameboy_rom_title_adapter import GameboyRomTitleAdapter
    a = make_adapter(GameboyRomTitleAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_n64_rom_name_roundtrip(tmp_path):
    from picard.adapters.n64_rom_name_adapter import N64RomNameAdapter
    a = make_adapter(N64RomNameAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_ps1_cd_label_roundtrip(tmp_path):
    from picard.adapters.ps1_cd_label_adapter import Ps1CdLabelAdapter
    a = make_adapter(Ps1CdLabelAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_savegame_comment_roundtrip(tmp_path):
    from picard.adapters.savegame_comment_adapter import SavegameCommentAdapter
    a = make_adapter(SavegameCommentAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_gamedata_json_desc_roundtrip(tmp_path):
    from picard.adapters.gamedata_json_desc_adapter import GamedataJsonDescAdapter
    a = make_adapter(GamedataJsonDescAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


# -- CAD/engineering adapters --

def test_kicad_pcb_roundtrip(tmp_path):
    from picard.adapters.kicad_pcb_adapter import KicadPcbAdapter
    a = make_adapter(KicadPcbAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_step_ap242_roundtrip(tmp_path):
    from picard.adapters.step_ap242_adapter import StepAp242Adapter
    a = make_adapter(StepAp242Adapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_eagle_sch_desc_roundtrip(tmp_path):
    from picard.adapters.eagle_sch_desc_adapter import EagleSchDescAdapter
    a = make_adapter(EagleSchDescAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


# -- GIS/geographic adapters --

def test_mkv_title_roundtrip(tmp_path):
    from picard.adapters.mkv_title_adapter import MkvTitleAdapter
    a = make_adapter(MkvTitleAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_osm_note_tag_roundtrip(tmp_path):
    from picard.adapters.osm_note_tag_adapter import OsmNoteTagAdapter
    a = make_adapter(OsmNoteTagAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_geotiff_metadata_roundtrip(tmp_path):
    from picard.adapters.geotiff_metadata_adapter import GeotiffMetadataAdapter
    a = make_adapter(GeotiffMetadataAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_gpkg_description_roundtrip(tmp_path):
    from picard.adapters.gpkg_description_adapter import GpkgDescriptionAdapter
    a = make_adapter(GpkgDescriptionAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_mbtiles_description_roundtrip(tmp_path):
    from picard.adapters.mbtiles_description_adapter import MbtilesDescriptionAdapter
    a = make_adapter(MbtilesDescriptionAdapter, tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    assert asyncio.run(a.read_chunk(ref)) == CHUNK
    assert asyncio.run(a.delete_chunk(ref))


def test_osm_changeset_comment_skips_without_token():
    from picard.adapters.osm_changeset_comment_adapter import OsmChangesetCommentAdapter
    a = OsmChangesetCommentAdapter()
    assert a.profile().name == "osm-changeset-comment"


def test_list_chunks_returns_list(tmp_path):
    from picard.adapters.h265_sei_adapter import H265SeiAdapter
    a = make_adapter(H265SeiAdapter, tmp_path)
    import asyncio
    asyncio.run(a.write_chunk(CHUNK))
    chunks = asyncio.run(a.list_chunks("mftest"))
    assert isinstance(chunks, list)
    assert len(chunks) >= 1


def test_health_check(tmp_path):
    from picard.adapters.kicad_pcb_adapter import KicadPcbAdapter
    a = make_adapter(KicadPcbAdapter, tmp_path)
    import asyncio
    assert asyncio.run(a.health_check()) is True
