"""Tests for the XMPP pubsub adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("XMPP_JID"), reason="XMPP_JID not set")


def test_import_requires_slixmpp(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "slixmpp", None)
    if "picard.adapters.xmpp_pubsub_adapter" in sys.modules:
        del sys.modules["picard.adapters.xmpp_pubsub_adapter"]
    with pytest.raises((ImportError, SystemError)):
        import picard.adapters.xmpp_pubsub_adapter


def test_import_succeeds_with_slixmpp():
    pytest.importorskip("slixmpp")
    from picard.adapters.xmpp_pubsub_adapter import XmppPubsubAdapter
    assert XmppPubsubAdapter().profile().name == "xmpp-pubsub"
