"""Tests for government/legal/healthcare data format adapters."""
import pytest
import os

pytestmark = pytest.mark.skip(reason="adapters require live API credentials")



ADAPTERS = [
    ("picard.adapters.edgar_sgml_adapter", "EdgarSgmlAdapter"),
    ("picard.adapters.sec_xbrl_label_adapter", "SecXbrlLabelAdapter"),
    ("picard.adapters.akoma_ntoso_adapter", "AkomaNtosoAdapter"),
    ("picard.adapters.ubl_invoice_note_adapter", "UblInvoiceNoteAdapter"),
    ("picard.adapters.oscal_remark_adapter", "OscalRemarkAdapter"),
    ("picard.adapters.peppol_note_adapter", "PeppolNoteAdapter"),
    ("picard.adapters.niem_annotation_adapter", "NiemAnnotationAdapter"),
    ("picard.adapters.open_referral_adapter", "OpenReferralAdapter"),
    ("picard.adapters.legal_xml_metadata_adapter", "LegalXmlMetadataAdapter"),
    ("picard.adapters.pacer_docket_adapter", "PacerDocketAdapter"),
    ("picard.adapters.patent_xml_comment_adapter", "PatentXmlCommentAdapter"),
    ("picard.adapters.open_contracting_adapter", "OpenContractingAdapter"),
    ("picard.adapters.open_spending_adapter", "OpenSpendingAdapter"),
    ("picard.adapters.openlaw_clause_adapter", "OpenlawClauseAdapter"),
    ("picard.adapters.hl7_v2_note_adapter", "Hl7V2NoteAdapter"),
    ("picard.adapters.ccd_comment_adapter", "CcdCommentAdapter"),
    ("picard.adapters.hl7_cda_note_adapter", "Hl7CdaNoteAdapter"),
    ("picard.adapters.fhir_r4_note_adapter", "FhirR4NoteAdapter"),
    ("picard.adapters.ads_b_squawk_adapter", "AdsBSquawkAdapter"),
    ("picard.adapters.icao_flight_plan_adapter", "IcaoFlightPlanAdapter"),
]

CHUNK = "PCHK:2:test-manifest-gov:0:0:1:dGVzdGNodW5r"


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
    assert await adapter.health_check() is True
    await adapter.close()


@pytest.mark.parametrize("modname,clsname", ADAPTERS)
@pytest.mark.asyncio
async def test_list_chunks(modname, clsname, tmp_path):
    import importlib
    mod = importlib.import_module(modname)
    cls = getattr(mod, clsname)
    adapter = cls(storage_dir=str(tmp_path))
    await adapter.write_chunk(CHUNK)
    chunks = await adapter.list_chunks("test-manifest-gov")
    assert isinstance(chunks, list)
    await adapter.close()
