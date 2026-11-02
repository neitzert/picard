"""Dashboard hardening: token auth, Origin parsing, and input validation.

These use a real loopback client (not Starlette's exempt "testclient") so the
network checks actually run.
"""
from __future__ import annotations

import tomllib

import httpx
import pytest

from picard import web
from picard.web import _AUTH_COOKIE, _AUTH_TOKEN, app

ORIGIN = {"Origin": "http://127.0.0.1:8471"}
TOKEN = {"X-Picard-Token": _AUTH_TOKEN}

GOOD_ADAPTER = '''
from picard.adapters.base import Adapter

_NAME = "x"
_BASE = "https://example.com"
_TOKEN_ENV = "X_TOKEN"
_API_DOCS_URL = "https://example.com/docs"
_API_VERSION = "1"
_LAST_VERIFIED = "2026-01-01"
_AUTH_TYPE = "none"


class XAdapter(Adapter):
    def __init__(self, base=_BASE):
        self._base = base

    def profile(self): ...
    async def write_chunk(self, c): ...
    async def read_chunk(self, r): ...
    async def delete_chunk(self, r): ...
    async def list_chunks(self, m): ...
    async def health_check(self): ...
    async def close(self): ...
'''


def client(**kw):
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 40000))
    return httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1:8471", **kw
    )


@pytest.fixture
def anon():
    return client()


@pytest.fixture
def authed():
    return client(headers={**TOKEN, **ORIGIN})


@pytest.mark.asyncio
class TestAuthentication:
    async def test_api_requires_token(self, anon):
        r = await anon.get("/api/config")
        assert r.status_code == 401

    async def test_ui_requires_token(self, anon):
        r = await anon.get("/")
        assert r.status_code == 401
        assert "picard web" in r.text

    async def test_wrong_token_rejected(self, anon):
        r = await anon.get("/api/config", headers={"X-Picard-Token": "nope"})
        assert r.status_code == 401
        r = await anon.get("/", params={"token": "nope"})
        assert r.status_code == 401

    async def test_header_token_works(self, anon):
        r = await anon.get("/api/config", headers=TOKEN)
        assert r.status_code == 200

    async def test_bearer_token_works(self, anon):
        r = await anon.get("/api/config", headers={"Authorization": f"Bearer {_AUTH_TOKEN}"})
        assert r.status_code == 200

    async def test_login_url_sets_strict_httponly_cookie(self, anon):
        r = await anon.get("/", params={"token": _AUTH_TOKEN})
        assert r.status_code == 303 and r.headers["location"] == "/"
        cookie = r.headers["set-cookie"].lower()
        assert _AUTH_COOKIE in cookie
        assert "httponly" in cookie and "samesite=strict" in cookie
        assert _AUTH_TOKEN not in r.headers["location"]

    async def test_cookie_then_authorizes(self, anon):
        r = await anon.get("/", params={"token": _AUTH_TOKEN})
        cookies = {_AUTH_COOKIE: _AUTH_TOKEN}
        r2 = await anon.get("/api/config", cookies=cookies)
        assert r2.status_code == 200
        r3 = await anon.get("/", cookies=cookies)
        assert r3.status_code == 200 and "PICARD" in r3.text

    async def test_token_in_query_only_honoured_on_root(self, anon):
        r = await anon.get("/api/config", params={"token": _AUTH_TOKEN})
        assert r.status_code == 401

    async def test_login_url_helper(self):
        assert web.login_url("127.0.0.1", 8471).endswith(f"/?token={_AUTH_TOKEN}")


@pytest.mark.asyncio
class TestRequestOrigin:
    @pytest.mark.parametrize("origin", [
        "http://localhost.evil.com",
        "http://127.0.0.1.evil.com",
        "http://localhost@evil.com",
        "https://localhost",
        "null",
    ])
    async def test_lookalike_origins_rejected(self, authed, origin):
        r = await authed.post("/api/config", json={}, headers={"Origin": origin})
        assert r.status_code == 403

    @pytest.mark.parametrize("origin", [
        "http://localhost:8471", "http://127.0.0.1:8471", "http://[::1]:8471",
    ])
    async def test_real_loopback_origins_accepted(self, authed, origin):
        r = await authed.post("/api/config", json={}, headers={"Origin": origin})
        assert r.status_code != 403

    async def test_cross_site_fetch_rejected_even_for_get(self, authed):
        r = await authed.get("/api/config", headers={"Sec-Fetch-Site": "cross-site"})
        assert r.status_code == 403

    @pytest.mark.parametrize("site", ["same-origin", "same-site", "none"])
    async def test_same_site_fetch_allowed(self, authed, site):
        r = await authed.get("/api/config", headers={"Sec-Fetch-Site": site})
        assert r.status_code == 200

    async def test_unknown_host_rejected(self, authed):
        r = await authed.get("/api/config", headers={"Host": "evil.example"})
        assert r.status_code == 403

    async def test_csp_tightened(self, authed):
        r = await authed.get("/api/config")
        csp = r.headers["content-security-policy"]
        for part in ("base-uri 'none'", "object-src 'none'", "form-action 'self'",
                     "frame-ancestors 'none'"):
            assert part in csp


@pytest.mark.asyncio
class TestWizardSave:
    @pytest.fixture
    def adapters_dir(self, tmp_path, monkeypatch):
        d = tmp_path / "adapters"
        d.mkdir()
        (d / "base.py").write_text("# real base")
        (d / "__init__.py").write_text("# real init")
        (d / "existing_adapter.py").write_text("# existing")
        monkeypatch.setattr(web, "__file__", str(tmp_path / "web.py"))
        return d

    async def test_saves_new_valid_adapter(self, authed, adapters_dir):
        r = await authed.post("/api/wizard/save",
                              json={"code": GOOD_ADAPTER, "filename": "fresh_adapter.py"})
        assert r.status_code == 200
        assert (adapters_dir / "fresh_adapter.py").read_text() == GOOD_ADAPTER.strip()

    @pytest.mark.parametrize("name", [
        "base.py", "__init__.py", "existing_adapter.py", "EXISTING_ADAPTER.PY", "Base.py",
    ])
    async def test_never_overwrites_existing_modules(self, authed, adapters_dir, name):
        before = {p.name: p.read_text() for p in adapters_dir.iterdir()}
        r = await authed.post("/api/wizard/save", json={"code": GOOD_ADAPTER, "filename": name})
        assert r.status_code in (400, 409)
        assert {p.name: p.read_text() for p in adapters_dir.iterdir()} == before

    async def test_rejects_code_that_fails_validation(self, authed, adapters_dir):
        r = await authed.post("/api/wizard/save",
                              json={"code": GOOD_ADAPTER + "\nimport os\nos.system('calc')\n",
                                    "filename": "evil_adapter.py"})
        assert r.status_code == 422
        assert "import time" in str(r.json())
        assert not (adapters_dir / "evil_adapter.py").exists()

    async def test_rejects_syntax_errors(self, authed, adapters_dir):
        r = await authed.post("/api/wizard/save",
                              json={"code": "def (:", "filename": "broken_adapter.py"})
        assert r.status_code == 422

    @pytest.mark.parametrize("name", ["../x.py", "a/b.py", "a b.py", "x.txt", "x.py.exe", ""])
    async def test_rejects_bad_filenames(self, authed, adapters_dir, name):
        r = await authed.post("/api/wizard/save", json={"code": GOOD_ADAPTER, "filename": name})
        assert r.status_code == 400

    async def test_requires_auth(self, anon, adapters_dir):
        r = await anon.post("/api/wizard/save", headers=ORIGIN,
                            json={"code": GOOD_ADAPTER, "filename": "fresh_adapter.py"})
        assert r.status_code == 401
        assert not (adapters_dir / "fresh_adapter.py").exists()


@pytest.mark.asyncio
class TestTorConfig:
    @pytest.fixture
    def home(self, tmp_path, monkeypatch):
        monkeypatch.setenv("USERPROFILE", str(tmp_path))
        monkeypatch.setenv("HOME", str(tmp_path))
        return tmp_path

    @pytest.mark.parametrize("binary", [
        "cmd.exe", "C:\\Windows\\System32\\cmd.exe", "/bin/sh", "powershell",
        'tor"\n[env]\nPATH="x', "tor\nbinary=\"evil\"", "torrent.exe", "evil/tor.sh",
    ])
    async def test_only_tor_binaries_accepted(self, authed, home, binary):
        r = await authed.post("/api/tor/config", json={"binary": binary})
        assert r.status_code == 400
        assert not (home / ".picard" / "picard.toml").exists()

    @pytest.mark.parametrize("port", [0, 70000, -1, "abc", None])
    async def test_bad_ports_rejected(self, authed, home, port):
        r = await authed.post("/api/tor/config", json={"binary": "tor", "socks_port": port})
        assert r.status_code == 400

    @pytest.mark.parametrize("host", ['a"b', "a\nb", "a b", "a;b"])
    async def test_bad_hosts_rejected(self, authed, home, host):
        r = await authed.post("/api/tor/config", json={"binary": "tor", "socks_host": host})
        assert r.status_code == 400

    async def test_valid_config_roundtrips_as_toml(self, authed, home):
        fake = home / "tor.exe"
        fake.write_text("x")
        r = await authed.post("/api/tor/config",
                              json={"binary": str(fake), "socks_port": 9150, "socks_host": "127.0.0.1"})
        assert r.status_code == 200
        parsed = tomllib.loads((home / ".picard" / "picard.toml").read_text())
        assert parsed["tor"] == {"binary": str(fake), "socks_port": 9150, "socks_host": "127.0.0.1"}

    async def test_missing_binary_path_rejected(self, authed, home):
        r = await authed.post("/api/tor/config", json={"binary": str(home / "nope" / "tor.exe")})
        assert r.status_code == 400


@pytest.mark.asyncio
class TestEnvCredentials:
    @pytest.fixture
    def cfg(self, tmp_path, monkeypatch):
        path = tmp_path / "picard.toml"
        monkeypatch.setattr(web, "_LLM_CONFIG_PATH", path)
        return path

    def _known(self):
        names = sorted(web._known_env_names())
        assert names, "adapters should declare at least one env var"
        return names[0]

    @pytest.mark.parametrize("name", [
        "PATH", "PYTHONPATH", "LD_PRELOAD", "COMSPEC", "PICARD_PASSPHRASE", "lower_case",
        "A", "X\n[tor]\nbinary", "NOT_DECLARED_ANYWHERE_123",
    ])
    async def test_only_declared_names_accepted(self, authed, cfg, name, monkeypatch):
        monkeypatch.setenv("PATH_BEFORE", "1")
        r = await authed.post("/api/credentials/env", json={"name": name, "value": "v"})
        assert r.status_code == 400
        assert not cfg.exists()

    @pytest.mark.parametrize("value", ["a\nb", "a\r\nb", "a\x00b", "x" * 5000])
    async def test_bad_values_rejected(self, authed, cfg, value):
        r = await authed.post("/api/credentials/env", json={"name": self._known(), "value": value})
        assert r.status_code == 400

    async def test_hostile_value_roundtrips_without_injection(self, authed, cfg, monkeypatch):
        name = self._known()
        monkeypatch.delenv(name, raising=False)
        value = 'p"a\\ss" # [tor] binary = "evil"'
        r = await authed.post("/api/credentials/env", json={"name": name, "value": value})
        assert r.status_code == 200
        parsed = tomllib.loads(cfg.read_text())
        assert parsed["env"][name] == value
        assert "tor" not in parsed
        monkeypatch.delenv(name, raising=False)


@pytest.mark.asyncio
class TestLlmModelsProxy:
    @pytest.mark.parametrize("url", [
        "file:///etc/passwd", "ftp://example.com", "gopher://x",
        "http://user:pw@example.com", "javascript:alert(1)", "//example.com", "",
    ])
    async def test_rejects_non_http_and_credentialed_urls(self, authed, url):
        r = await authed.get("/api/llm/models", params={"url": url})
        assert r.status_code in (400, 422)

    async def test_key_is_taken_from_header_not_query(self, authed, monkeypatch):
        seen = {}

        class FakeResp:
            content = b'{"data": []}'
            def raise_for_status(self): pass
            def json(self): return {"data": []}

        class FakeClient:
            def __init__(self, *a, **kw): seen["kw"] = kw
            async def __aenter__(self): return self
            async def __aexit__(self, *a): return False
            async def get(self, url, headers=None):
                seen["url"], seen["headers"] = url, headers or {}
                return FakeResp()

        monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
        r = await authed.get(
            "/api/llm/models",
            params={"url": "http://localhost:11434/v1", "key": "QUERY-KEY"},
            headers={"X-LLM-Key": "HEADER-KEY"},
        )
        assert r.status_code == 200
        assert seen["headers"]["Authorization"] == "Bearer HEADER-KEY"
        assert "QUERY-KEY" not in str(seen)
        assert seen["kw"].get("follow_redirects") is False
