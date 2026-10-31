import asyncio
from picard.adapters.gcp_dialogflow_note_adapter import GcpDialogflowNoteAdapter

def test_gcp_dialogflow_note_round_trip(tmp_path):
    async def _run():
        a = GcpDialogflowNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-dialogflow-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

def test_gcp_dialogflow_note_health(tmp_path):
    async def _run():
        a = GcpDialogflowNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
