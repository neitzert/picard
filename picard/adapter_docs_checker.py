"""Detect API docs changes for PICARD adapters via content hashing.

Each adapter stores _API_DOCS_URL (where the spec lives) and _API_DOCS_HASH
(a short SHA-256 fingerprint of the page content at last verification). This
module fetches live content, strips structural HTML noise so nav/footer updates
don't flip the hash, and compares fingerprints to flag real spec changes.
"""

from __future__ import annotations

import asyncio
import hashlib
import html as _html_mod
import re
import sys
from pathlib import Path
from typing import Sequence

try:
    import aiohttp
except ImportError:  # pragma: no cover
    aiohttp = None  # type: ignore[assignment]


# ── HTML stripping ────────────────────────────────────────────────────────────

# Block-level noise elements whose entire subtree we discard before hashing.
_NOISE_TAGS = {
    "script", "style", "nav", "footer", "header", "aside",
    "noscript", "iframe", "svg", "figure", "form", "dialog",
    "banner", "navigation",
}

_TAG_RE = re.compile(r"<[^>]+>", re.DOTALL)
_ENTITY_RE = re.compile(r"&#?\w+;")
_WHITESPACE_RE = re.compile(r"\s{2,}")


def _strip_and_normalize(html: str) -> str:
    """Strip structural HTML noise and return normalized plain text.

    Removes entire subtrees for nav/footer/header/script/style elements so that
    layout changes (menu updates, cookie banners, analytics snippets) do not
    produce false-positive hash changes.  Only spec content -- headings,
    paragraphs, code blocks, tables -- survives.
    """
    # Remove noise subtrees (open tag ... close tag, non-greedy per element).
    for tag in _NOISE_TAGS:
        # Remove self-closing occurrences first.
        html = re.sub(
            rf"<{tag}[^>]*/\s*>",
            " ",
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        # Remove open...close pairs (may span many lines).
        html = re.sub(
            rf"<{tag}[\s>].*?</{tag}\s*>",
            " ",
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )

    # Strip all remaining tags.
    html = _TAG_RE.sub(" ", html)

    # Decode HTML entities.
    html = _html_mod.unescape(html)

    # Collapse whitespace.
    html = _WHITESPACE_RE.sub(" ", html).strip()

    return html


# ── Fetching ──────────────────────────────────────────────────────────────────

_USER_AGENT = "PICARD-AdapterChecker/1.0"
_TIMEOUT = aiohttp.ClientTimeout(total=15) if aiohttp else None


async def fetch_docs_content(url: str, *, timeout: int = 10) -> str | None:
    """Fetch a docs URL and return normalised plain-text content, or None on error.

    - HTML pages are stripped of noise and returned as plain text.
    - JSON/YAML responses are returned as-is (whitespace normalised).
    - 4xx/5xx responses and network errors return None.
    """
    if aiohttp is None:
        return None

    tout = aiohttp.ClientTimeout(total=timeout)
    headers = {"User-Agent": _USER_AGENT}
    try:
        async with aiohttp.ClientSession(headers=headers, timeout=tout) as session:
            async with session.get(url, ssl=False, allow_redirects=True) as resp:
                if resp.status >= 400:
                    return None
                ct = resp.headers.get("Content-Type", "")
                raw = await resp.text(errors="replace")
    except Exception:
        return None

    if "html" in ct.lower():
        return _strip_and_normalize(raw)

    # JSON / YAML / plain text: just normalise whitespace.
    return _WHITESPACE_RE.sub(" ", raw).strip()


# ── Hashing ───────────────────────────────────────────────────────────────────

def compute_hash(content: str) -> str:
    """Return a short SHA-256 fingerprint of *content* (16 hex chars, 64-bit)."""
    return "sha256:" + hashlib.sha256(content.encode()).hexdigest()[:16]


# ── Adapter file helpers ──────────────────────────────────────────────────────

_URL_RE = re.compile(r'_API_DOCS_URL\s*=\s*"([^"]+)"')
_HASH_RE = re.compile(r'_API_DOCS_HASH\s*=\s*"([^"]+)"')
_LAST_VER_RE = re.compile(r'(_LAST_VERIFIED\s*=\s*"[^"]*")')


def _read_meta(src: str) -> tuple[str | None, str | None]:
    """Return (_API_DOCS_URL, _API_DOCS_HASH) from adapter source, or None."""
    url_m = _URL_RE.search(src)
    hash_m = _HASH_RE.search(src)
    return (url_m.group(1) if url_m else None,
            hash_m.group(1) if hash_m else None)


async def check_adapter_file(path: Path) -> dict:
    """Check one adapter file for docs changes.

    Returns a dict with keys:
      adapter   -- filename
      url       -- _API_DOCS_URL value (or None)
      status    -- "changed" | "unchanged" | "new" | "fetch_error" | "no_url"
      old_hash  -- stored hash (or None)
      new_hash  -- freshly computed hash (or None on fetch failure)
    """
    try:
        src = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return {"adapter": path.name, "url": None, "status": "fetch_error",
                "old_hash": None, "new_hash": None}

    url, old_hash = _read_meta(src)

    if not url:
        return {"adapter": path.name, "url": None, "status": "no_url",
                "old_hash": None, "new_hash": None}

    content = await fetch_docs_content(url)
    if content is None:
        return {"adapter": path.name, "url": url, "status": "fetch_error",
                "old_hash": old_hash, "new_hash": None}

    new_hash = compute_hash(content)

    if old_hash is None:
        status = "new"
    elif old_hash == new_hash:
        status = "unchanged"
    else:
        status = "changed"

    return {"adapter": path.name, "url": url, "status": status,
            "old_hash": old_hash, "new_hash": new_hash}


async def check_adapters(
    adapters_dir: Path,
    *,
    names: list[str] | None = None,
    concurrency: int = 20,
) -> list[dict]:
    """Check multiple adapters concurrently.

    If *names* is given, only those adapter filenames (with or without .py) are
    checked.  Otherwise all .py files in *adapters_dir* are checked.
    """
    if names:
        paths: list[Path] = []
        for n in names:
            if not n.endswith(".py"):
                # Try both bare name and _adapter.py / .py suffixes.
                candidates = list(adapters_dir.glob(f"{n}*.py"))
                if candidates:
                    paths.extend(candidates)
                else:
                    paths.append(adapters_dir / f"{n}.py")
            else:
                paths.append(adapters_dir / n)
    else:
        paths = sorted(
            p for p in adapters_dir.iterdir()
            if p.suffix == ".py" and not p.name.startswith("__") and p.name != "base.py"
        )

    sem = asyncio.Semaphore(concurrency)

    async def _bounded(p: Path) -> dict:
        async with sem:
            return await check_adapter_file(p)

    return await asyncio.gather(*(_bounded(p) for p in paths))


# ── Hash population ───────────────────────────────────────────────────────────

async def populate_hashes(
    adapters_dir: Path,
    *,
    concurrency: int = 20,
    dry_run: bool = False,
) -> dict:
    """Fetch docs for all unique _API_DOCS_URL values and write _API_DOCS_HASH.

    Deduplicates URLs so each unique docs page is fetched only once regardless
    of how many adapters reference it.  Only adds _API_DOCS_HASH where it is
    not already present.

    Returns {"fetched": N, "patched": N, "skipped": N, "errors": N}.
    """
    # Gather all adapter files and their URLs.
    files = sorted(
        p for p in adapters_dir.iterdir()
        if p.suffix == ".py" and not p.name.startswith("__") and p.name != "base.py"
    )

    # Map url -> list of paths that reference it.
    url_to_paths: dict[str, list[Path]] = {}
    no_url_count = 0
    already_hashed = 0

    for p in files:
        try:
            src = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        url, existing_hash = _read_meta(src)
        if not url:
            no_url_count += 1
            continue
        if existing_hash:
            already_hashed += 1
            continue
        url_to_paths.setdefault(url, []).append(p)

    unique_urls = list(url_to_paths)
    sem = asyncio.Semaphore(concurrency)

    async def _fetch_one(url: str) -> tuple[str, str | None]:
        async with sem:
            content = await fetch_docs_content(url)
        return url, (compute_hash(content) if content else None)

    print(
        f"  Fetching {len(unique_urls)} unique docs URLs "
        f"(covering {sum(len(v) for v in url_to_paths.values())} adapters) ...",
        flush=True,
    )

    fetch_results = await asyncio.gather(*(_fetch_one(u) for u in unique_urls))

    hash_map: dict[str, str] = {u: h for u, h in fetch_results if h}
    fetch_errors = sum(1 for _, h in fetch_results if h is None)
    fetched = len(hash_map)

    patched = 0
    skipped = 0

    for url, paths in url_to_paths.items():
        h = hash_map.get(url)
        if not h:
            skipped += len(paths)
            continue
        new_line = f'_API_DOCS_HASH = "{h}"'
        for p in paths:
            if dry_run:
                patched += 1
                continue
            try:
                src = p.read_text(encoding="utf-8", errors="ignore")
                if "_API_DOCS_HASH" in src:
                    patched += 1  # already there from a concurrent run
                    continue
                # Insert after _LAST_VERIFIED line.
                if _LAST_VER_RE.search(src):
                    new_src = _LAST_VER_RE.sub(r"\1\n" + new_line, src)
                else:
                    # Fallback: append before first class definition.
                    new_src = src.replace(
                        "\nclass ", f"\n{new_line}\n\nclass ", 1
                    )
                p.write_text(new_src, encoding="utf-8")
                patched += 1
            except Exception:
                skipped += 1

    return {
        "fetched": fetched,
        "patched": patched,
        "skipped": skipped + no_url_count,
        "errors": fetch_errors,
        "already_hashed": already_hashed,
    }
