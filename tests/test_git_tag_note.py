import asyncio
from picard.adapters.git_tag_note_adapter import GitTagNoteAdapter


def test_git_tag_note_round_trip(tmp_path):
    async def _run():
        a = GitTagNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "git-tag-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_git_tag_note_health(tmp_path):
    async def _run():
        a = GitTagNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
