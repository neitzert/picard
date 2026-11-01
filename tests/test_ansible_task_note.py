import asyncio, os
import pytest
from picard.adapters.ansible_task_note_adapter import AnsibleTaskNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ANSIBLE_TASK_TOKEN"),
    reason="ANSIBLE_TASK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ANSIBLE_TASK_TOKEN"), reason="ANSIBLE_TASK_TOKEN not set")


def test_ansible_task_note_round_trip():
    async def _run():
        a = AnsibleTaskNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ansible-task-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ANSIBLE_TASK_TOKEN"), reason="ANSIBLE_TASK_TOKEN not set")


def test_ansible_task_note_health():
    async def _run():
        a = AnsibleTaskNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
