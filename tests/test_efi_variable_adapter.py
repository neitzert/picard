import pytest
import os

pytest.importorskip("picard.adapters.efi_variable_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.efi_variable_adapter import EfiVariableAdapter


@pytest.mark.asyncio
async def test_write_read_delete(tmp_path, monkeypatch):
    monkeypatch.setattr("picard.adapters.efi_variable_adapter._EFIVAR_DIR", str(tmp_path))
    a = EfiVariableAdapter()
    ref = await a.write_chunk("hello-efi")
    assert ref.adapter_name == "efi-variable"
    data = await a.read_chunk(ref)
    assert data == "hello-efi"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr("picard.adapters.efi_variable_adapter._EFIVAR_DIR", str(tmp_path))
    a = EfiVariableAdapter()
    ref = await a.write_chunk("efi-manifest-q-data")
    refs = await a.list_chunks("efi-manifest-q")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check(tmp_path, monkeypatch):
    monkeypatch.setattr("picard.adapters.efi_variable_adapter._EFIVAR_DIR", str(tmp_path))
    a = EfiVariableAdapter()
    assert await a.health_check() is True
