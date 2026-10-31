"""Tests for telecommunications protocol adapters."""
import asyncio
import pytest
from picard.chunker import Chunk

TELECOM_ADAPTERS = [
    ("picard.adapters.sip_reason_adapter", "SipReasonAdapter"),
    ("picard.adapters.sip_p_asserted_id_adapter", "SipPAssertedIdAdapter"),
    ("picard.adapters.sdp_tool_attribute_adapter", "SdpToolAttributeAdapter"),
    ("picard.adapters.sdp_custom_attribute_adapter", "SdpCustomAttributeAdapter"),
    ("picard.adapters.rtcp_sdes_name_adapter", "RtcpSdesNameAdapter"),
    ("picard.adapters.rtcp_sdes_note_adapter", "RtcpSdesNoteAdapter"),
    ("picard.adapters.h323_nonstandard_adapter", "H323NonStandardAdapter"),
    ("picard.adapters.diameter_custom_avp_adapter", "DiameterCustomAvpAdapter"),
    ("picard.adapters.radius_vendor_attr_adapter", "RadiusVendorAttrAdapter"),
    ("picard.adapters.sctp_ppid_adapter", "SctpPpidAdapter"),
    ("picard.adapters.webrtc_data_channel_adapter", "WebrtcDataChannelAdapter"),
    ("picard.adapters.stun_username_attr_adapter", "StunUsernameAttrAdapter"),
    ("picard.adapters.megaco_extension_adapter", "MegacoExtensionAdapter"),
    ("picard.adapters.mgcp_x_header_adapter", "MgcpXHeaderAdapter"),
    ("picard.adapters.isup_optional_adapter", "IsupOptionalAdapter"),
    ("picard.adapters.ss7_map_extension_adapter", "Ss7MapExtensionAdapter"),
    ("picard.adapters.lte_nas_spare_adapter", "LteNasSpareAdapter"),
    ("picard.adapters.gnr_rrc_spare_adapter", "FiveGNrRrcSpareAdapter"),
    ("picard.adapters.gsm_sms_udh_adapter", "GsmSmsUdhAdapter"),
    ("picard.adapters.cdma_burst_adapter", "CdmaBurstAdapter"),
]

@pytest.mark.parametrize("mod,cls", TELECOM_ADAPTERS)
def test_telecom_adapter_roundtrip(mod, cls):
    import importlib
    m = importlib.import_module(mod)
    adapter = getattr(m, cls)()
    chunk = Chunk(version=1, manifest_id="mfst-tel-01", block_index=0, chunk_index=0, total_chunks=1, payload=b"telecom-test")
    encoded = chunk.encode()

    async def run():
        ref = await adapter.write_chunk(encoded)
        assert ref.adapter_name
        result = await adapter.read_chunk(ref)
        assert result == encoded
        chunks = await adapter.list_chunks("mfst-tel-01")
        assert isinstance(chunks, list)
        deleted = await adapter.delete_chunk(ref)
        assert deleted

    asyncio.run(run())

