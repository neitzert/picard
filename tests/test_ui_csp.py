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
        scripts = re.findall(r"<script\b[^>]*>", UI, re.I)
        assert scripts == ['<script nonce="__CSP_NONCE__">'] * 2, scripts  # the data-css loader and the app
        assert UI.lower().count("<style") == 1
        assert '<style nonce="__CSP_NONCE__">' in UI
        assert "<link" not in UI.lower(), "an external stylesheet would need its own CSP source"
        assert "eval(" not in UI and "new Function(" not in UI

    def test_no_inline_style_attributes_anywhere(self):
        """322 of them used to force style-src-attr 'unsafe-inline'; the policy now forbids them."""
        assert not re.search(r"""\sstyle\s*=""", UI, re.I), re.findall(r"""\sstyle\s*=.{0,40}""", UI)[:3]
        assert "setAttribute('style'" not in UI and 'setAttribute("style"' not in UI

    def test_generated_classes_are_all_defined_and_none_hides_an_element(self):
        """display:none must stay on the CSSOM path: script reads and resets el.style.display."""
        used = set(re.findall(r"\bu-[0-9a-f]{7}\b", UI.split("</style>")[1]))
        rules = dict(re.findall(r"^\.(u-[0-9a-f]{7})\{([^}]*)\}$", UI, re.M))
        assert used and used <= set(rules), sorted(used - set(rules))[:5]
        assert len(rules) >= 150
        hiding = [n for n, body in rules.items() if re.search(r"display\s*:\s*none", body)]
        assert hiding == [], hiding

    def test_utility_classes_beat_the_base_layer_like_an_inline_style_did(self):
        css = UI[UI.index("<style"):UI.index("</style>")]
        assert css.count("@layer base {") == 1
        layer_end = css.index("\n}\n", css.index("@layer base {"))
        assert ".u-" in css[layer_end:] and ".c-orange{" in css[layer_end:]
        assert ".u-" not in css[:layer_end].split("@layer base {")[1]

    def test_elements_that_start_hidden_use_data_css(self):
        assert len(re.findall(r'data-css="[^"]*display:none', UI)) >= 8
        for ident in ("fs-detail", "wizard-save-btn", "fs-deleted-card"):
            tag = re.search(rf'<[^>]*id="{ident}"[^>]*>', UI).group(0)
            assert "display:none" in tag and "data-css=" in tag, ident

    def test_dynamic_values_go_through_data_css_or_a_choice_of_classes(self):
        assert re.findall(r'data-css="[^"]*\$\{', UI), "arbitrary dynamic styles use data-css"
        for cls in ("c-accent", "c-orange", "c-green", "c-text2", "bg-green", "bg-orange", "bg-surface2"):
            assert f".{cls}{{" in UI

    def test_the_loader_runs_before_the_body_so_nothing_flashes(self):
        head = UI[:UI.index("</head>")]
        assert "MutationObserver" in head and "style.cssText" in head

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
        assert "style-src-attr 'none'" in csp
        assert "unsafe-inline" not in csp, "no directive allows anything inline any more"
        nonce = re.search(r"nonce-([\w-]+)", csp).group(1)
        assert f'<style nonce="{nonce}">' in r.text

    async def test_both_scripts_and_the_stylesheet_carry_the_nonce(self):
        r = await client().get("/")
        nonce = re.search(r"nonce-([\w-]+)", r.headers["content-security-policy"]).group(1)
        assert r.text.count(f'<script nonce="{nonce}">') == 2
        assert r.text.count(f'<style nonce="{nonce}">') == 1
        assert "__CSP_NONCE__" not in r.text

    async def test_api_responses_carry_a_policy_too(self):
        r = await client().get("/api/config")
        assert "script-src 'nonce-" in r.headers["content-security-policy"]

    async def test_served_page_has_no_inline_handlers(self):
        r = await client().get("/")
        assert INLINE_HANDLER.findall(r.text) == []
