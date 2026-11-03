"""The dashboard runs under a nonce-based CSP with no inline event handlers.

script-src used to need 'unsafe-inline' because ui.html carried 70-odd onclick=
attributes, so any injected markup could run script. Handlers are now
data-on-* attributes dispatched by one listener, and only the page's own
<script nonce> executes.

The behavior of the dispatcher was checked in real Chrome (every handler fired,
same calls and arguments as before, injected handlers blocked); these tests keep
the static invariants from regressing.
"""
from __future__ import annotations

import html as htmllib
import json
import re
from pathlib import Path

import httpx
import pytest

from picard import web

UI = (Path(web.__file__).parent / "ui.html").read_text(encoding="utf-8")
HEADERS = {"X-Picard-Token": web._AUTH_TOKEN}

INLINE_HANDLER = re.compile(
    r"""\son(?:click|dblclick|change|input|keydown|keyup|keypress|submit|load|error|focus|blur|"""
    r"""mouse\w+|drag\w+|drop|toggle|select|reset|wheel|touch\w+|pointer\w+)\s*=\s*["']""",
    re.I,
)


def client():
    transport = httpx.ASGITransport(app=web.app, client=("127.0.0.1", 40002))
    return httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1:8471", headers=HEADERS,
    )


class TestStaticInvariants:
    def test_no_inline_event_handler_attributes(self):
        hits = [m.group(0).strip() for m in INLINE_HANDLER.finditer(UI)]
        assert hits == [], f"inline handlers found: {hits[:5]}"

    def test_nothing_else_inline_that_csp_would_block(self):
        assert "javascript:" not in UI.lower()
        assert len(re.findall(r"<script\b", UI, re.I)) == 1
        assert '<script nonce="__CSP_NONCE__">' in UI
        assert UI.lower().count("<style") == 1
        assert '<style nonce="__CSP_NONCE__">' in UI
        assert "stylesheet" not in UI.lower()
        assert "eval(" not in UI and "new Function(" not in UI

    def test_no_external_resources_the_csp_would_refuse(self):
        # the Google Fonts <link> violated style-src and never loaded
        assert "fonts.googleapis.com" not in UI

    def _action_names(self) -> set[str]:
        block = re.search(r"const ACTION_NAMES = new Set\(\[(.*?)\]\);", UI, re.S)
        assert block, "ACTION_NAMES missing"
        return set(re.findall(r"'(\w+)'", block.group(1)))

    def test_every_static_data_attribute_names_an_allowed_defined_function(self):
        names = self._action_names()
        specs = re.findall(r"data-on-(click|change|input|keydown)='([^']*)'", UI)
        assert len(specs) >= 40
        for etype, raw in specs:
            spec = json.loads(htmllib.unescape(raw))
            assert spec["f"] in names, f"{spec['f']} not in ACTION_NAMES"
            assert isinstance(spec["a"], list)

    def test_every_dynamic_call_names_an_allowed_defined_function(self):
        names = self._action_names()
        calls = re.findall(r"onAct\('(click|change|input|keydown)',\s*'(\w+)'", UI)
        assert len(calls) >= 20
        for _etype, fn in calls:
            assert fn in names, f"onAct references {fn}, which is not in ACTION_NAMES"

    def test_every_allowed_name_is_a_defined_function(self):
        for name in self._action_names():
            assert re.search(rf"(?:async\s+)?function\s+{name}\s*\(", UI), f"{name} is not defined"

    def test_special_cases_became_named_functions(self):
        for name in ("llmUseSelectedModel", "fsHideDetail"):
            assert name in self._action_names()
        assert '"key":"Enter"' in UI  # wizard input only reacts to Enter

    def test_dispatcher_listens_for_every_converted_event_type(self):
        assert "['click', 'change', 'input', 'keydown']" in UI
        types = set(re.findall(r"data-on-(\w+)=", UI)) | set(
            re.findall(r"onAct\('(\w+)'", UI)
        )
        assert types <= {"click", "change", "input", "keydown"}

    def test_dynamic_values_cannot_break_out_of_the_attribute(self):
        # onAct HTML-escapes the JSON; the old code concatenated values into JS source
        helper = re.search(r"function onAct\(.*?\n}\n", UI, re.S).group(0)
        for ch in ("&amp;", "&#39;", "&lt;", "&gt;"):
            assert ch in helper


@pytest.mark.asyncio
class TestServedPage:
    async def test_nonce_in_header_matches_the_script_tag(self):
        r = await client().get("/")
        assert r.status_code == 200
        csp = r.headers["content-security-policy"]
        nonce = re.search(r"script-src 'nonce-([\w-]+)'", csp).group(1)
        assert f'<script nonce="{nonce}">' in r.text
        assert "__CSP_NONCE__" not in r.text

    async def test_each_response_gets_a_fresh_unguessable_nonce(self):
        c = client()
        nonces = set()
        for _ in range(5):
            r = await c.get("/")
            nonces.add(re.search(r"nonce-([\w-]+)", r.headers["content-security-policy"]).group(1))
        assert len(nonces) == 5 and all(len(n) >= 16 for n in nonces)

    async def test_script_src_has_no_unsafe_inline_or_eval(self):
        r = await client().get("/")
        script_src = re.search(r"script-src ([^;]*)", r.headers["content-security-policy"]).group(1)
        assert "unsafe-inline" not in script_src and "unsafe-eval" not in script_src
        assert "'self'" not in script_src and "*" not in script_src
        csp = r.headers["content-security-policy"]
        style_src = re.search(r"style-src ([^;]*)", csp).group(1)
        assert style_src.startswith("'nonce-") and "unsafe-inline" not in style_src
        assert "style-src-attr 'unsafe-inline'" in csp
        nonce = re.search(r"nonce-([\w-]+)", csp).group(1)
        assert f'<style nonce="{nonce}">' in r.text

    async def test_api_responses_carry_a_policy_too(self):
        r = await client().get("/api/config")
        assert "script-src 'nonce-" in r.headers["content-security-policy"]

    async def test_served_page_has_no_inline_handlers(self):
        r = await client().get("/")
        assert INLINE_HANDLER.findall(r.text) == []
