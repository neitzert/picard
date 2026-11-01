import asyncio, os
import pytest
from picard.adapters.rust_cfg_note_adapter import RustCfgNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RUST_CFG_TOKEN"),
    reason="RUST_CFG_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("RUST_CFG_TOKEN"), reason="RUST_CFG_TOKEN not set")

def test_rust_cfg_note_round_trip():
    async def _run():
        a = RustCfgNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "rust-cfg-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("RUST_CFG_TOKEN"), reason="RUST_CFG_TOKEN not set")

def test_rust_cfg_note_health():
    async def _run():
        a = RustCfgNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
