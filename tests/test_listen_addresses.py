"""Adapters and helpers must not listen on every interface by default."""
from __future__ import annotations

import asyncio
from unittest import mock

import pytest

from picard.netsafe import local_address_for


class TestLocalAddressFor:
    def test_loopback_destination_gives_loopback(self):
        assert local_address_for("127.0.0.1", 9) == "127.0.0.1"
        assert local_address_for("localhost", 9) in ("127.0.0.1", "::1")

    def test_result_is_never_the_wildcard(self):
        assert local_address_for("127.0.0.1", 5000) not in ("", "0.0.0.0", "::")


class TestDnsCompanion:
    def test_listens_on_loopback_by_default(self):
        from picard.adapters import dns_companion as dc
        args = dc._parse_args([])
        assert args.bind == "127.0.0.1" and args.port == 5354

    def test_bind_can_be_widened_explicitly(self):
        from picard.adapters import dns_companion as dc
        assert dc._parse_args(["--bind", "10.1.2.3", "--port", "5353"]).bind == "10.1.2.3"

    @pytest.mark.asyncio
    async def test_udp_endpoint_uses_the_requested_host(self):
        from picard.adapters import dns_companion as dc
        seen = {}

        class Stop(Exception):
            pass

        loop = asyncio.get_running_loop()

        async def fake_endpoint(factory, local_addr=None, **kw):
            seen["addr"] = local_addr
            raise Stop

        with mock.patch.object(loop, "create_datagram_endpoint", fake_endpoint):
            with pytest.raises(Stop):
                await dc._serve_dns(5999)
            assert seen["addr"] == ("127.0.0.1", 5999)
            with pytest.raises(Stop):
                await dc._serve_dns(5999, "10.0.0.7")
            assert seen["addr"] == ("10.0.0.7", 5999)

    @pytest.mark.asyncio
    async def test_warns_when_exposed(self, capsys):
        from picard.adapters import dns_companion as dc

        async def fake_unix(path):
            return None

        async def fake_dns(port, host):
            return None

        with mock.patch.object(dc, "_serve_unix", fake_unix), mock.patch.object(dc, "_serve_dns", fake_dns):
            await dc._main(5354, "/tmp/x.sock", "0.0.0.0")
            assert "no authentication" in capsys.readouterr().err
            await dc._main(5354, "/tmp/x.sock")
            assert "no authentication" not in capsys.readouterr().err


class TestKnx:
    def test_no_wildcard_default(self):
        from picard.adapters.knx_group_adapter import KnxGroupAdapter
        assert KnxGroupAdapter()._local_ip is None

    def test_explicit_local_ip_is_kept(self):
        from picard.adapters.knx_group_adapter import KnxGroupAdapter
        assert KnxGroupAdapter(local_ip="192.168.1.5")._local_ip == "192.168.1.5"
