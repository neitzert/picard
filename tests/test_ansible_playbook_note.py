import asyncio, os
import pytest
from picard.adapters.ansible_playbook_note_adapter import AnsiblePlaybookNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ANSIBLE_PLAYBOOK_TOKEN"),
    reason="ANSIBLE_PLAYBOOK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ANSIBLE_PLAYBOOK_TOKEN"), reason="ANSIBLE_PLAYBOOK_TOKEN not set")


def test_ansible_playbook_note_round_trip():
    async def _run():
        a = AnsiblePlaybookNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ansible-playbook-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ANSIBLE_PLAYBOOK_TOKEN"), reason="ANSIBLE_PLAYBOOK_TOKEN not set")


def test_ansible_playbook_note_health():
    async def _run():
        a = AnsiblePlaybookNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
