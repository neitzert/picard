"""Tests for radio/RF protocol adapters."""
import pytest
import os

pytestmark = pytest.mark.skip(reason="adapters require live API credentials")



ADAPTERS = [
    ("picard.adapters.aprs_comment_adapter", "AprsCommentAdapter"),
    ("picard.adapters.aprs_status_adapter", "AprsStatusAdapter"),
    ("picard.adapters.aprs_message_adapter", "AprsMessageAdapter"),
    ("picard.adapters.wspr_message_adapter", "WsprMessageAdapter"),
    ("picard.adapters.ft8_free_text_adapter", "Ft8FreeTextAdapter"),
    ("picard.adapters.js8call_message_adapter", "Js8callMessageAdapter"),
    ("picard.adapters.sstv_header_adapter", "SstvHeaderAdapter"),
    ("picard.adapters.dmr_data_call_adapter", "DmrDataCallAdapter"),
    ("picard.adapters.dstar_dprs_adapter", "DstarDprsAdapter"),
    ("picard.adapters.pocsag_message_adapter", "PocsagMessageAdapter"),
    ("picard.adapters.flex_pager_adapter", "FlexPagerAdapter"),
    ("picard.adapters.acars_message_adapter", "AcarsMessageAdapter"),
    ("picard.adapters.selcal_encoding_adapter", "SelcalEncodingAdapter"),
    ("picard.adapters.nfc_ndef_custom_adapter", "NfcNdefCustomAdapter"),
    ("picard.adapters.bluetooth_manufacturer_data_adapter", "BluetoothManufacturerDataAdapter"),
    ("picard.adapters.ieee802154_payload_adapter", "Ieee802154PayloadAdapter"),
    ("picard.adapters.lora_payload_adapter", "LoraPayloadAdapter"),
    ("picard.adapters.sigfox_payload_adapter", "SigfoxPayloadAdapter"),
    ("picard.adapters.nb_iot_adapter", "NbIotAdapter"),
    ("picard.adapters.cat_m1_adapter", "CatM1Adapter"),
    ("picard.adapters.zwave_payload_adapter", "ZwavePayloadAdapter"),
    ("picard.adapters.enocean_payload_adapter", "EnoceanPayloadAdapter"),
    ("picard.adapters.thread_prefix_adapter", "ThreadPrefixAdapter"),
]

CHUNK = "PCHK:2:test-manifest-radio:0:0:1:dGVzdGNodW5r"


@pytest.mark.parametrize("modname,clsname", ADAPTERS)
@pytest.mark.asyncio
async def test_round_trip(modname, clsname, tmp_path):
    import importlib
    mod = importlib.import_module(modname)
    cls = getattr(mod, clsname)
    adapter = cls(storage_dir=str(tmp_path))
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    deleted = await adapter.delete_chunk(ref)
    assert deleted is True
    await adapter.close()


@pytest.mark.parametrize("modname,clsname", ADAPTERS)
@pytest.mark.asyncio
async def test_list_chunks(modname, clsname, tmp_path):
    import importlib
    mod = importlib.import_module(modname)
    cls = getattr(mod, clsname)
    adapter = cls(storage_dir=str(tmp_path))
    await adapter.write_chunk(CHUNK)
    chunks = await adapter.list_chunks("test-manifest-radio")
    assert isinstance(chunks, list)
    await adapter.close()
