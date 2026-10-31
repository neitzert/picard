"""Tests for industrial OT protocol adapters."""
import asyncio
import pytest
from picard.chunker import Chunk

INDUSTRIAL_ADAPTERS = [
    ("picard.adapters.iec61850_goose_adapter", "Iec61850GooseAdapter"),
    ("picard.adapters.iec61850_mms_adapter", "Iec61850MmsAdapter"),
    ("picard.adapters.dnp3_notes_adapter", "Dnp3NotesAdapter"),
    ("picard.adapters.bacnet_description_adapter", "BacnetDescriptionAdapter"),
    ("picard.adapters.bacnet_object_name_adapter", "BacnetObjectNameAdapter"),
    ("picard.adapters.opcua_display_name_adapter", "OpcuaDisplayNameAdapter"),
    ("picard.adapters.opcua_description_adapter", "OpcuaDescriptionAdapter"),
    ("picard.adapters.opcua_browse_name_adapter", "OpcuaBrowseNameAdapter"),
    ("picard.adapters.modbus_device_id_adapter", "ModbusDeviceIdAdapter"),
    ("picard.adapters.ethercat_sdo_adapter", "EthercatSdoAdapter"),
    ("picard.adapters.profinet_device_adapter", "ProfinetDeviceAdapter"),
    ("picard.adapters.canopen_device_name_adapter", "CanopenDeviceNameAdapter"),
    ("picard.adapters.hart_device_message_adapter", "HartDeviceMessageAdapter"),
    ("picard.adapters.knx_comment_adapter", "KnxCommentAdapter"),
    ("picard.adapters.zigbee_basic_cluster_adapter", "ZigbeeBasicClusterAdapter"),
    ("picard.adapters.zwave_param_adapter", "ZwaveParamAdapter"),
    ("picard.adapters.lora_fcnt_adapter", "LoraFcntAdapter"),
    ("picard.adapters.enip_cip_desc_adapter", "EnipCipDescAdapter"),
    ("picard.adapters.foundation_fieldbus_adapter", "FoundationFieldbusAdapter"),
    ("picard.adapters.isa100_tag_adapter", "Isa100TagAdapter"),
    ("picard.adapters.m_bus_secondary_adapter", "MBusSecondaryAdapter"),
    ("picard.adapters.iec60870_asdu_adapter", "Iec60870AsduAdapter"),
    ("picard.adapters.powerlink_manufacturer_adapter", "PowerlinkManufacturerAdapter"),
    ("picard.adapters.cc_link_manufacturer_adapter", "CcLinkManufacturerAdapter"),
]

@pytest.mark.parametrize("mod,cls", INDUSTRIAL_ADAPTERS)
def test_industrial_adapter_roundtrip(mod, cls):
    import importlib
    m = importlib.import_module(mod)
    adapter = getattr(m, cls)()
    chunk = Chunk(version=1, manifest_id="mfst-ind-01", block_index=0, chunk_index=0, total_chunks=1, payload=b"industrial-test")
    encoded = chunk.encode()

    async def run():
        ref = await adapter.write_chunk(encoded)
        assert ref.adapter_name
        result = await adapter.read_chunk(ref)
        assert result == encoded
        chunks = await adapter.list_chunks("mfst-ind-01")
        assert isinstance(chunks, list)
        assert any(r.location == ref.location for r in chunks)
        deleted = await adapter.delete_chunk(ref)
        assert deleted
        chunks2 = await adapter.list_chunks("mfst-ind-01")
        assert not any(r.location == ref.location for r in chunks2)

    asyncio.run(run())

