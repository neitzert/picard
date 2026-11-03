# Dashboard browser test

`probe.js` drives the real dashboard in headless Chrome; `../test_ui_browser.py` starts the server,
runs it and asserts on what it reports.

It checks what the Python tests cannot: that the page works under its Content-Security-Policy
(every `data-on-*` handler fires with the right arguments, nothing trips the policy), and that
injected markup is refused (inline handlers, `<script>` without the nonce, `javascript:` URLs,
injected `<style>` and stylesheet links).

```
cd tests/ui
npm install                      # puppeteer-core only; it does not download a browser
```

then, from the repository root:

```
PICARD_UI_TESTS=1 python -m pytest tests/test_ui_browser.py      # bash
set PICARD_UI_TESTS=1 && python -m pytest tests/test_ui_browser.py   # Windows cmd
```

Chrome or Edge is found in the usual places; set `CHROME_PATH` otherwise. Without
`PICARD_UI_TESTS` the test is skipped, so the normal suite needs neither Node nor a browser.
`node_modules/` is ignored by git.
