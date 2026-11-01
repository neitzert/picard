"""Tests for miscellaneous novel substrate adapters."""
import pytest
import os

pytestmark = pytest.mark.skip(reason="adapters require live API credentials")



ADAPTERS = [
    ("picard.adapters.gps_nmea_comment_adapter", "GpsNmeaCommentAdapter"),
    ("picard.adapters.ais_safety_message_adapter", "AisSafetyMessageAdapter"),
    ("picard.adapters.ais_binary_message_adapter", "AisBinaryMessageAdapter"),
    ("picard.adapters.asterix_reserved_adapter", "AsterixReservedAdapter"),
    ("picard.adapters.vdl_mode2_remark_adapter", "VdlMode2RemarkAdapter"),
    ("picard.adapters.amateur_beacon_adapter", "AmateurBeaconAdapter"),
    ("picard.adapters.ax25_packet_adapter", "Ax25PacketAdapter"),
    ("picard.adapters.slow_iot_encoding_adapter", "SlowIotEncodingAdapter"),
    ("picard.adapters.magnetic_stripe_adapter", "MagneticStripeAdapter"),
    ("picard.adapters.pdf417_macro_adapter", "Pdf417MacroAdapter"),
    ("picard.adapters.datamatrix_gi_adapter", "DatamatrixGiAdapter"),
    ("picard.adapters.rfid_epc_adapter", "RfidEpcAdapter"),
    ("picard.adapters.contactless_card_adapter", "ContactlessCardAdapter"),
    ("picard.adapters.scada_historian_adapter", "ScadaHistorianAdapter"),
    ("picard.adapters.coap_location_query_adapter", "CoapLocationQueryAdapter"),
    ("picard.adapters.lwm2m_resource_adapter", "Lwm2mResourceAdapter"),
    ("picard.adapters.matter_attribute_adapter", "MatterAttributeAdapter"),
    ("picard.adapters.ocpp_note_adapter", "OcppNoteAdapter"),
    ("picard.adapters.openadr_signal_adapter", "OpenAdrSignalAdapter"),
    ("picard.adapters.modbus_rtu_comment_adapter", "ModbusRtuCommentAdapter"),
    ("picard.adapters.nmea2000_pgn_adapter", "Nmea2000PgnAdapter"),
    ("picard.adapters.seatalk_adapter", "SeatalkAdapter"),
]

ADAPTERS_HAMLIB = [
    ("picard.adapters.rig_control_comment_adapter", "RigControlCommentAdapter"),
]

CHUNK = "PCHK:2:test-manifest-misc:0:0:1:dGVzdGNodW5r"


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
    chunks = await adapter.list_chunks("test-manifest-misc")
    assert isinstance(chunks, list)
    await adapter.close()


@pytest.mark.asyncio
async def test_rig_control_health(tmp_path):
    """rig-control-comment health_check returns bool (may be False if rigctl absent)."""
    import importlib
    mod = importlib.import_module("picard.adapters.rig_control_comment_adapter")
    adapter = mod.RigControlCommentAdapter(storage_dir=str(tmp_path))
    result = await adapter.health_check()
    assert isinstance(result, bool)
    await adapter.close()
