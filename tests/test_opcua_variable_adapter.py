"""Tests for the OPC-UA variable adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("OPCUA_SERVER_URL"), reason="OPCUA_SERVER_URL not set")


def test_import_requires_asyncua(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "asyncua", None)
    if "picard.adapters.opcua_variable_adapter" in sys.modules:
        monkeypatch.delitem(sys.modules, "picard.adapters.opcua_variable_adapter")
    with pytest.raises((ImportError, SystemError)):
        import picard.adapters.opcua_variable_adapter


def test_import_succeeds():
    import sys
    from unittest.mock import MagicMock
    mod = sys.modules.get("asyncua")
    if isinstance(mod, MagicMock):
        pytest.skip("asyncua is mocked by another test module; not actually installed")
    pytest.importorskip("asyncua")
    from picard.adapters.opcua_variable_adapter import OpcuaVariableAdapter
    assert OpcuaVariableAdapter().profile().name == "opcua-variable"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.opcua_variable_adapter import OpcuaVariableAdapter
    from picard.chunker import Chunk
    a = OpcuaVariableAdapter(server_url=os.environ["OPCUA_SERVER_URL"])
    enc = Chunk(version=1, manifest_id="live", block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
