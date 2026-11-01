import asyncio, os
import pytest
from picard.adapters.bluetooth_hci_note_adapter import BluetoothHciNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BLE_DEVICE_ADDR"),
    reason="BLE_DEVICE_ADDR not set",
)



@pytest.mark.skipif(not os.getenv("BLUETOOTH_HCI_TOKEN"), reason="BLUETOOTH_HCI_TOKEN not set")


def test_bluetooth_hci_note_round_trip():
    async def _run():
        a = BluetoothHciNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "bluetooth-hci-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BLUETOOTH_HCI_TOKEN"), reason="BLUETOOTH_HCI_TOKEN not set")


def test_bluetooth_hci_note_health():
    async def _run():
        a = BluetoothHciNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
