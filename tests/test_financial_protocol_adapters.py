"""Tests for financial and trading protocol adapters."""
import asyncio
import pytest
from picard.chunker import Chunk

FINANCE_ADAPTERS = [
    ("picard.adapters.fix_text_field_adapter", "FixTextFieldAdapter"),
    ("picard.adapters.fix_encoded_text_adapter", "FixEncodedTextAdapter"),
    ("picard.adapters.swift_mt72_adapter", "SwiftMt72Adapter"),
    ("picard.adapters.swift_mt79_adapter", "SwiftMt79Adapter"),
    ("picard.adapters.iso20022_ustrd_adapter", "Iso20022UstrdAdapter"),
    ("picard.adapters.sepa_remittance_adapter", "SepaRemittanceAdapter"),
    ("picard.adapters.xbrl_footnote_adapter", "XbrlFootnoteAdapter"),
    ("picard.adapters.fpml_remark_adapter", "FpmlRemarkAdapter"),
    ("picard.adapters.itch_stock_locate_adapter", "ItchStockLocateAdapter"),
    ("picard.adapters.ouch_token_adapter", "OuchTokenAdapter"),
    ("picard.adapters.glimpse_system_event_adapter", "GlimpseSystemEventAdapter"),
    ("picard.adapters.cme_mdp3_desc_adapter", "CmeMdp3DescAdapter"),
    ("picard.adapters.bloomberg_memo_adapter", "BloombergMemoAdapter"),
    ("picard.adapters.openfigi_name_adapter", "OpenFigiNameAdapter"),
    ("picard.adapters.fix_order_text_adapter", "FixOrderTextAdapter"),
    ("picard.adapters.swift_gpi_tracker_adapter", "SwiftGpiTrackerAdapter"),
    ("picard.adapters.iso8583_field60_adapter", "Iso8583Field60Adapter"),
    ("picard.adapters.nacha_description_adapter", "NachaDescriptionAdapter"),
    ("picard.adapters.wire_remittance_adapter", "WireRemittanceAdapter"),
    ("picard.adapters.ripple_memo_adapter", "RippleMemoAdapter"),
]

@pytest.mark.parametrize("mod,cls", FINANCE_ADAPTERS)
def test_finance_adapter_roundtrip(mod, cls):
    import importlib
    m = importlib.import_module(mod)
    adapter = getattr(m, cls)()
    chunk = Chunk(version=1, manifest_id="mfst-fin-01", block_index=0, chunk_index=0, total_chunks=1, payload=b"finance-test")
    encoded = chunk.encode()

    async def run():
        ref = await adapter.write_chunk(encoded)
        assert ref.adapter_name
        result = await adapter.read_chunk(ref)
        assert result == encoded
        chunks = await adapter.list_chunks("mfst-fin-01")
        assert isinstance(chunks, list)
        deleted = await adapter.delete_chunk(ref)
        assert deleted

    asyncio.run(run())

