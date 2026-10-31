import asyncio
from picard.adapters.my_pt_hub_note_adapter import MyPtHubNoteAdapter


def test_my_pt_hub_note_round_trip(tmp_path):
    async def _run():
        a = MyPtHubNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "my-pt-hub-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_my_pt_hub_note_health(tmp_path):
    async def _run():
        a = MyPtHubNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
