"""Tests for the MQTT message adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("MQTT_BROKER"), reason="MQTT_BROKER not set")


def test_import_requires_aiomqtt(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "aiomqtt", None)
    if "picard.adapters.mqtt_message_adapter" in sys.modules:
        del sys.modules["picard.adapters.mqtt_message_adapter"]
    with pytest.raises((ImportError, SystemError)):
        import picard.adapters.mqtt_message_adapter


def test_import_succeeds():
    pytest.importorskip("aiomqtt")
    from picard.adapters.mqtt_message_adapter import MqttMessageAdapter
    assert MqttMessageAdapter().profile().name == "mqtt-message"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.mqtt_message_adapter import MqttMessageAdapter
    from picard.chunker import Chunk
    a = MqttMessageAdapter(
        broker=os.environ["MQTT_BROKER"],
        port=int(os.environ.get("MQTT_PORT", "1883")),
        topic=os.environ.get("MQTT_TOPIC", "picard/test"),
    )
    enc = Chunk(version=1, manifest_id="live", block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
