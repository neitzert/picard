// Drives the real dashboard in Chrome and reports what happened. Used by tests/test_ui_browser.py.
//
//   node probe.js <loginUrl>        prints one JSON object on the last line of stdout
//
// What it does: logs in with the one-time URL, seeds data so every renderer emits its buttons,
// replaces each dispatchable function with a recording spy, fires every data-on-* element, and
// then tries to inject markup the Content-Security-Policy must refuse.
const puppeteer = require('puppeteer-core');

const loginUrl = process.argv[2];
const chromePath = process.env.CHROME_PATH;

// Handlers that are real code (not just a call), checked separately through their effect.
const NOT_SPIED = new Set(['llmUseSelectedModel', 'fsHideDetail']);
const SEL = {
  click: '[data-on-click]', change: '[data-on-change]',
  input: '[data-on-input]', keydown: '[data-on-keydown]',
};
const INLINE = '[onclick],[onchange],[oninput],[onkeydown],[onsubmit],[onload],[onerror]';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({ executablePath: chromePath, headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const consoleErrors = [];
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 200)); });
  page.on('pageerror', (e) => consoleErrors.push('pageerror: ' + String(e).slice(0, 200)));
  page.on('dialog', (d) => d.accept().catch(() => {}));

  const resp = await page.goto(loginUrl, { waitUntil: 'networkidle2' });
  const cspHeader = resp.headers()['content-security-policy'] || '';
  await page.waitForSelector('#theme-dark-btn');

  // Seed: adapters (one with an apostrophe in its name), folders, a file, a peer, and a deleted
  // file so the "Deleted files" card renders its Restore and Purge buttons.
  await page.evaluate(async () => {
    const j = (url, body) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    await j('/api/config', { rm_mode: 'tombstone' });
    await j('/api/adapters/configure', { name: "it's-fs", type: 'filesystem', params: { root_dir: 'x' } });
    await j('/api/adapters/configure', { name: 'second', type: 'filesystem', params: { root_dir: 'y' } });
    await j('/api/adapters/configure', { name: 'gh', type: 'github', params: {} });
    await j('/api/fs/mkdir', { path: '/docs', parents: true });
    await j('/api/fs/mkdir', { path: "/docs/o'brien", parents: true });
    await j('/api/peers', { url: 'http://peer.example:9000', adapters: [] });
    for (const name of ["it's.txt", 'gone.txt']) {
      const fd = new FormData();
      fd.append('file', new Blob(['hello world']), name);
      fd.append('path', '/docs');
      await fetch('/api/fs/write', { method: 'POST', body: fd });
    }
    await fetch('/api/fs/rm?path=' + encodeURIComponent('/docs/gone.txt'), { method: 'DELETE' });
  });
  await page.reload({ waitUntil: 'networkidle2' });
  await page.waitForSelector('#theme-dark-btn');

  const panels = await page.$$eval('.nav-item', (els) => els.map((e) => e.dataset.panel));
  for (const p of panels) {
    await page.click(`.nav-item[data-panel="${p}"]`);
    await sleep(600);
  }
  await page.click('.nav-item[data-panel="filesystem"]');
  await page.evaluate(() => window.loadFsLs && window.loadFsLs('/docs'));
  await sleep(700);

  // Open the real configure modal once so its own buttons exist.
  await page.click('.nav-item[data-panel="adapters"]');
  await sleep(400);
  await page.evaluate(() => {
    const btn = document.querySelector('[data-on-click*="openConfigure"]');
    if (btn) btn.click();
  });
  await sleep(300);

  const names = await page.evaluate(() => [...ACTION_NAMES]);
  const spied = names.filter((n) => !NOT_SPIED.has(n));
  await page.evaluate((spied) => {
    window.__calls = [];
    const ser = (a) => {
      if (a instanceof Event) return '$event:' + a.type;
      if (a instanceof Element) return '$el:' + a.tagName.toLowerCase();
      if (a && typeof a === 'object' && a.constructor && a.constructor.name === 'FileList') return '$files';
      return JSON.stringify(a);
    };
    for (const n of spied) window[n] = (...a) => { window.__calls.push(n + '(' + a.map(ser).join(', ') + ')'); };
  }, spied);

  const inlineBefore = await page.evaluate((q) => document.querySelectorAll(q).length, INLINE);
  const triggered = await page.evaluate((SEL) => {
    let n = 0;
    for (const [type, sel] of Object.entries(SEL)) {
      document.querySelectorAll(sel).forEach((el) => {
        n++;
        if (type === 'click') el.click();
        else if (type === 'keydown') {
          el.dispatchEvent(new KeyboardEvent('keydown', { key: 'a', bubbles: true }));
          el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
        } else el.dispatchEvent(new Event(type, { bubbles: true }));
      });
    }
    return n;
  }, SEL);
  await sleep(300);
  const calls = await page.evaluate(() => window.__calls);
  const coverage = {};
  for (const n of spied) coverage[n] = calls.filter((c) => c.startsWith(n + '(')).length;

  // Handlers that were inline code, checked through their effect.
  const special = await page.evaluate(() => {
    const out = {};
    const sel = document.getElementById('llm-model-select');
    const target = document.getElementById('llm-model');
    if (sel && target) {
      const o = document.createElement('option'); o.value = 'gpt-x'; o.textContent = 'gpt-x';
      sel.appendChild(o); sel.value = 'gpt-x'; target.value = '';
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      out.modelCopied = target.value;
    }
    const detail = document.getElementById('fs-detail');
    if (detail) {
      detail.style.display = 'block';
      const btn = [...detail.querySelectorAll('button')].find((b) => b.textContent.trim() === '×');
      if (btn) { btn.click(); out.detailHidden = detail.style.display; }
    }
    const wiz = document.getElementById('wizard-url');
    if (wiz) {
      window.__calls.length = 0;
      wiz.dispatchEvent(new KeyboardEvent('keydown', { key: 'a', bubbles: true }));
      const before = window.__calls.length;
      wiz.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
      out.enterRunsWizardOnly = before === 0 && window.__calls.length === 1;
    }
    return out;
  });

  // counted before the injection below, which adds inline handlers of its own on purpose
  const inlineAfter = await page.evaluate((q) => document.querySelectorAll(q).length, INLINE);
  const errorsBeforeInjection = consoleErrors.length;

  // Anything an attacker could inject must be refused by the policy.
  const injection = await page.evaluate(async () => {
    window.__ran = [];
    const d = document.createElement('div');
    d.innerHTML = '<button id="evil" onclick="window.__ran.push(\'inline-handler\')">x</button>'
      + '<img src="x" onerror="window.__ran.push(\'img-onerror\')">';
    document.body.appendChild(d);
    document.getElementById('evil').click();
    const s = document.createElement('script');
    s.textContent = "window.__ran.push('injected-script')";
    document.body.appendChild(s);
    const a = document.createElement('a');
    a.href = "javascript:window.__ran.push('js-url')";
    document.body.appendChild(a); a.click();
    const before = getComputedStyle(document.body).outlineStyle;
    const st = document.createElement('style');
    st.textContent = 'body{outline:6px solid red !important}';
    document.head.appendChild(st);
    const ln = document.createElement('link');
    ln.rel = 'stylesheet'; ln.href = 'data:text/css,body{outline:6px solid red !important}';
    document.head.appendChild(ln);
    await new Promise((r) => setTimeout(r, 400));
    // a style attribute (the old way) must now be refused...
    const attr = document.createElement('div');
    attr.setAttribute('style', 'color:rgb(1,2,3)');
    document.body.appendChild(attr);
    // ...while the CSSOM, and the data-css loader built on it, keep working
    const cssom = document.createElement('div');
    document.body.appendChild(cssom);
    cssom.style.color = 'rgb(4,5,6)';
    const viaData = document.createElement('div');
    viaData.setAttribute('data-css', 'color:rgb(7,8,9);display:inline-block');
    document.body.appendChild(viaData);
    await new Promise((r) => setTimeout(r, 100));
    const startsHidden = (id) => {
      const e = document.getElementById(id);
      return !!e && getComputedStyle(e).display === 'none' && e.style.display === 'none';
    };
    return {
      ran: window.__ran,
      injectedStyleApplied: getComputedStyle(document.body).outlineStyle !== before,
      ownStylesApply: getComputedStyle(document.body).backgroundColor !== 'rgba(0, 0, 0, 0)',
      styleAttributeBlocked: getComputedStyle(attr).color !== 'rgb(1, 2, 3)',
      cssomAssignmentWorks: getComputedStyle(cssom).color === 'rgb(4, 5, 6)',
      dataCssApplied: getComputedStyle(viaData).color === 'rgb(7, 8, 9)' && viaData.style.display === 'inline-block',
      hiddenStartsHidden: ['fs-detail', 'wizard-save-btn', 'fs-upload-progress'].every(startsHidden),
    };
  });

  const isViolation = (e) => /Content Security Policy|Refused to/i.test(e);
  const result = {
    names: spied.length, triggered, callCount: calls.length, coverage,
    missing: spied.filter((n) => coverage[n] === 0),
    special, injection, inlineBefore, inlineAfter, cspHeader,
    // the page itself must never trip its own policy...
    violationsFromThePage: consoleErrors.slice(0, errorsBeforeInjection).filter(isViolation).length,
    // ...while the injected markup above must (proves the policy is actually enforced)
    violationsFromInjection: consoleErrors.slice(errorsBeforeInjection).filter(isViolation).length,
    pageErrors: consoleErrors.filter((e) => e.startsWith('pageerror')),
  };
  console.log(JSON.stringify(result));
  await browser.close();
})().catch((e) => { console.error('PROBE FAILED', e); process.exit(1); });
