import asyncio
from picard.adapters.adobe_experience_note_adapter import AdobeExperienceNoteAdapter

def test_adobe_experience_note_round_trip(tmp_path):
    async def _run():
        a = AdobeExperienceNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "adobe-experience-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

def test_adobe_experience_note_health(tmp_path):
    async def _run():
        a = AdobeExperienceNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
