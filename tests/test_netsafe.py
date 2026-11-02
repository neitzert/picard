"""Tests for picard.netsafe and the adapters that use it."""
from __future__ import annotations

import pytest

from picard.netsafe import is_loopback_host, require_http_url, resolve_password


class TestRequireHttpUrl:
    @pytest.mark.parametrize("url", ["http://a.example", "https://a.example:8443/x?y=1"])
    def test_accepts_http(self, url):
        assert require_http_url(url) == url

    @pytest.mark.parametrize(
        "url", ["file:///etc/passwd", "ftp://a.example/x", "gopher://a", "a.example", "", "http://", "urn:x:y"]
    )
    def test_rejects_other(self, url):
        with pytest.raises(ValueError):
            require_http_url(url)


class TestResolvePassword:
    def test_explicit_wins(self, monkeypatch):
        monkeypatch.setenv("X_PW", "env")
        assert resolve_password("given", "evil.example", default="d", env="X_PW", what="t") == "given"

    def test_explicit_empty_string_is_respected(self):
        assert resolve_password("", "evil.example", default="d", env="X_PW", what="t") == ""

    def test_env_beats_default(self, monkeypatch):
        monkeypatch.setenv("X_PW", "env")
        assert resolve_password(None, "localhost", default="d", env="X_PW", what="t") == "env"

    @pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "::1", "[::1]", "LOCALHOST"])
    def test_loopback_gets_default(self, host, monkeypatch):
        monkeypatch.delenv("X_PW", raising=False)
        assert resolve_password(None, host, default="d", env="X_PW", what="t") == "d"

    @pytest.mark.parametrize("host", ["10.0.0.5", "mq.example.com", "", None])
    def test_remote_without_password_raises(self, host, monkeypatch):
        monkeypatch.delenv("X_PW", raising=False)
        with pytest.raises(ValueError, match="X_PW"):
            resolve_password(None, host, default="d", env="X_PW", what="t")

    def test_is_loopback(self):
        assert is_loopback_host("127.0.0.1") and not is_loopback_host("127.0.0.2.evil.com")


class TestAdaptersUseIt:
    def test_rabbitmq_defaults_local_only(self, monkeypatch):
        monkeypatch.delenv("PICARD_RABBITMQ_PASSWORD", raising=False)
        from picard.adapters.rabbitmq_queue_adapter import RabbitmqQueueAdapter
        from picard.adapters.rabbitmq_exchange_adapter import RabbitmqExchangeAdapter
        for cls in (RabbitmqQueueAdapter, RabbitmqExchangeAdapter):
            assert cls()._password == "guest"
            with pytest.raises(ValueError):
                cls(host="mq.example.com")
            assert cls(host="mq.example.com", password="s3")._password == "s3"

    def test_stomp_defaults_local_only(self, monkeypatch):
        monkeypatch.delenv("PICARD_STOMP_PASSWORD", raising=False)
        from picard.adapters.stomp_adapter import StompAdapter
        assert StompAdapter()._password == "guest"
        with pytest.raises(ValueError):
            StompAdapter(host="broker.example.com")

    def test_neo4j_defaults_local_only(self, monkeypatch):
        monkeypatch.delenv("PICARD_NEO4J_PASSWORD", raising=False)
        from picard.adapters.neo4j_adapter import Neo4jAdapter
        assert Neo4jAdapter()._password == "neo4j"
        with pytest.raises(ValueError):
            Neo4jAdapter(uri="bolt://db.example.com:7687")
        assert Neo4jAdapter(uri="bolt://db.example.com:7687", password="x")._password == "x"

    @pytest.mark.parametrize("bad", ["file:///etc/passwd", "ftp://x/y"])
    def test_url_adapters_reject_non_http(self, bad):
        from picard.adapters.cosmos_memo_adapter import CosmosMemoAdapter
        from picard.adapters.jwt_adapter import JwtAdapter
        with pytest.raises(ValueError):
            CosmosMemoAdapter(rest_url=bad)
        with pytest.raises(ValueError):
            JwtAdapter(endpoint=bad)

    def test_jwt_without_endpoint_still_fine(self):
        from picard.adapters.jwt_adapter import JwtAdapter
        assert JwtAdapter()._endpoint is None


class TestMoreSecretDefaults:
    def test_jwt_has_no_shared_default_secret(self, monkeypatch):
        monkeypatch.delenv("PICARD_JWT_SECRET", raising=False)
        from picard.adapters.jwt_adapter import JwtAdapter
        a, b = JwtAdapter(), JwtAdapter()
        assert a._secret != b._secret and len(a._secret) >= 32
        assert "default" not in a._secret
        monkeypatch.setenv("PICARD_JWT_SECRET", "from-env")
        assert JwtAdapter()._secret == "from-env"
        assert JwtAdapter(secret="given")._secret == "given"

    def test_ldap_defaults_local_only(self, monkeypatch):
        monkeypatch.delenv("PICARD_LDAP_PASSWORD", raising=False)
        from picard.adapters.ldap_whoami_adapter import LdapWhoamiAdapter
        assert LdapWhoamiAdapter()._pw == "picard"
        with pytest.raises(ValueError):
            LdapWhoamiAdapter(server_url="ldap://dir.example.com:389")

    def test_bitcoin_defaults_local_only(self, monkeypatch):
        monkeypatch.delenv("PICARD_BITCOIN_RPC_PASSWORD", raising=False)
        from picard.adapters.bitcoin_opreturn_adapter import BitcoinOpReturnAdapter
        assert BitcoinOpReturnAdapter()._rpc_password == "bitcoin"
        with pytest.raises(ValueError):
            BitcoinOpReturnAdapter(rpc_host="node.example.com")
