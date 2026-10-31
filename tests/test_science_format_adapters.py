from __future__ import annotations
import os
import sys
import pytest

CHUNK = "PCHK:2:test-manifest:0:0:1:aGVsbG8td29ybGQ"

def test_fits_comment_adapter(tmp_path):
    from picard.adapters.fits_comment_adapter import FitsCommentAdapter
    a = FitsCommentAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_hdf5_attribute_adapter(tmp_path):
    pytest.importorskip("h5py")
    from picard.adapters.hdf5_attribute_adapter import Hdf5AttributeAdapter
    a = Hdf5AttributeAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_netcdf_attribute_adapter(tmp_path):
    from picard.adapters.netcdf_attribute_adapter import NetcdfAttributeAdapter
    a = NetcdfAttributeAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_dicom_private_tag_adapter(tmp_path):
    from picard.adapters.dicom_private_tag_adapter import DicomPrivateTagAdapter
    a = DicomPrivateTagAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_hl7_fhir_extension_adapter(tmp_path):
    from picard.adapters.hl7_fhir_extension_adapter import Hl7FhirExtensionAdapter
    a = Hl7FhirExtensionAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_nifti_description_adapter(tmp_path):
    from picard.adapters.nifti_description_adapter import NiftiDescriptionAdapter
    a = NiftiDescriptionAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_analyze_description_adapter(tmp_path):
    from picard.adapters.analyze_description_adapter import AnalyzeDescriptionAdapter
    a = AnalyzeDescriptionAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_minc2_attribute_adapter(tmp_path):
    pytest.importorskip("h5py")
    from picard.adapters.minc2_attribute_adapter import Minc2AttributeAdapter
    a = Minc2AttributeAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_pdb_remark_adapter(tmp_path):
    from picard.adapters.pdb_remark_adapter import PdbRemarkAdapter
    a = PdbRemarkAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_sdf_comment_adapter(tmp_path):
    from picard.adapters.sdf_comment_adapter import SdfCommentAdapter
    a = SdfCommentAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_cml_annotation_adapter(tmp_path):
    from picard.adapters.cml_annotation_adapter import CmlAnnotationAdapter
    a = CmlAnnotationAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_jcamp_dx_adapter(tmp_path):
    from picard.adapters.jcamp_dx_adapter import JcampDxAdapter
    a = JcampDxAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_zarr_metadata_adapter(tmp_path):
    from picard.adapters.zarr_metadata_adapter import ZarrMetadataAdapter
    a = ZarrMetadataAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_bids_description_adapter(tmp_path):
    from picard.adapters.bids_description_adapter import BidsDescriptionAdapter
    a = BidsDescriptionAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_brainvision_comment_adapter(tmp_path):
    from picard.adapters.brainvision_comment_adapter import BrainVisionCommentAdapter
    a = BrainVisionCommentAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_mzml_user_param_adapter(tmp_path):
    from picard.adapters.mzml_user_param_adapter import MzmlUserParamAdapter
    a = MzmlUserParamAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_isa_tab_description_adapter(tmp_path):
    from picard.adapters.isa_tab_description_adapter import IsaTabDescriptionAdapter
    a = IsaTabDescriptionAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_cif_comment_adapter(tmp_path):
    from picard.adapters.cif_comment_adapter import CifCommentAdapter
    a = CifCommentAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_edf_annotation_adapter(tmp_path):
    from picard.adapters.edf_annotation_adapter import EdfAnnotationAdapter
    a = EdfAnnotationAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_nwb_description_adapter(tmp_path):
    pytest.importorskip("h5py")
    from picard.adapters.nwb_description_adapter import NwbDescriptionAdapter
    a = NwbDescriptionAdapter(output_dir=tmp_path)
    import asyncio
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))
