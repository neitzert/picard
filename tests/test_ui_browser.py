"""Drives the real dashboard in headless Chrome.

The Python tests check the page's static invariants; this checks that the page actually works
under its Content-Security-Policy: every handler function fires with the right arguments, the
page never trips its own policy, and injected markup (inline handlers, scripts, styles) is refused.

Opt-in because it needs Node and Chrome:

    cd tests/ui && npm install        # puppeteer-core only, no browser download
    set PICARD_UI_TESTS=1             # or: export PICARD_UI_TESTS=1
    python -m pytest tests/test_ui_browser.py

Set CHROME_PATH if Chrome or Edge is not in a usual place.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).parent / "ui"


def _chrome() -> str | None:
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
        shutil.which("chromium-browser") or "",
    ]
    return next((c for c in candidates if c and Path(c).exists()), None)


NODE = shutil.which("node")
CHROME = _chrome()
READY = bool(NODE and CHROME and (HERE / "node_modules" / "puppeteer-core").is_dir())

pytestmark = pytest.mark.skipif(
    not (os.environ.get("PICARD_UI_TESTS") and READY),
    reason="opt-in: set PICARD_UI_TESTS=1 and run `npm install` in tests/ui (needs Node and Chrome)",
)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    home = tmp_path_factory.mktemp("home")
    (home / ".picard").mkdir()
    port = _free_port()
    env = {
        **os.environ,
        "PICARD_ACCEPT_TERMS": "1",
        "PICARD_PASSPHRASE": "ui-test-pass",
        "PYTHONIOENCODING": "utf-8",
        "USERPROFILE": str(home),
        "HOME": str(home),
    }
    # Output goes to a file, not a pipe: nobody drains a pipe after the first line, the server's
    # access log would fill it, and the server would block mid-request.
    log_path = home / "server.log"
    log = open(log_path, "w", encoding="utf-8")
    server = subprocess.Popen(
        [sys.executable, "-m", "picard.cli", "web", "--port", str(port), "--no-open"],
        env=env, stdout=log, stderr=subprocess.STDOUT, text=True,
    )
    try:
        url = None
        deadline = time.time() + 90
        while time.time() < deadline and url is None:
            for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
                if "token=" in line:
                    url = line.split("dashboard:")[-1].strip()
                    break
            else:
                if server.poll() is not None:
                    break
                time.sleep(0.3)
        assert url, "the dashboard did not print its login URL"
        proc = subprocess.run(
            [NODE, str(HERE / "probe.js"), url],
            # Chrome needs the real profile directories, not the throwaway home used for the server
            env={**os.environ, "CHROME_PATH": CHROME}, cwd=HERE,
            capture_output=True, text=True, timeout=300,
        )
        assert proc.returncode == 0, proc.stderr[:900]
        yield json.loads(proc.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
        log.close()


def test_no_inline_event_handlers_ever_appear(report):
    assert report["inlineBefore"] == 0 and report["inlineAfter"] == 0


def test_the_page_never_trips_its_own_policy(report):
    assert report["violationsFromThePage"] == 0
    assert report["pageErrors"] == []


def test_every_dispatchable_function_fires(report):
    assert report["names"] >= 40
    assert report["missing"] == [], f"never exercised: {report['missing']}"
    assert report["callCount"] >= report["triggered"] - 2  # a couple of elements fire none by design


def test_dynamic_buttons_pass_the_right_arguments(report):
    cov = report["coverage"]
    for name in ("openConfigure", "removeAdapter", "fsDelete", "fsUndelete", "fsPurge",
                 "updateAdapterRouting", "openEnvVarModal", "removePeer"):
        assert cov[name] >= 1, name


def test_handlers_that_were_inline_code_still_work(report):
    s = report["special"]
    assert s["modelCopied"] == "gpt-x"
    assert s["detailHidden"] == "none"
    assert s["enterRunsWizardOnly"] is True


def test_injected_markup_is_refused(report):
    inj = report["injection"]
    assert inj["ran"] == [], f"these ran: {inj['ran']}"
    assert inj["injectedStyleApplied"] is False
    assert report["violationsFromInjection"] >= 3, "the policy should have reported the attempts"


def test_the_page_still_renders_and_style_attributes_are_refused(report):
    inj = report["injection"]
    assert inj["ownStylesApply"] is True
    assert inj["styleAttributeBlocked"] is True, "an injected style attribute must not apply"
    assert inj["cssomAssignmentWorks"] is True, "el.style.x = ... is not covered by CSP and must keep working"
    assert inj["dataCssApplied"] is True, "the data-css loader applies declarations through the CSSOM"


def test_elements_that_start_hidden_keep_their_inline_display(report):
    """Script reads and resets el.style.display on these, so a class would break showing them."""
    assert report["injection"]["hiddenStartsHidden"] is True


def test_the_policy_header(report):
    csp = report["cspHeader"]
    assert "script-src 'nonce-" in csp and "style-src 'nonce-" in csp
    assert "style-src-attr 'none'" in csp
    assert "unsafe-inline" not in csp
