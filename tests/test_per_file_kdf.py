"""One Argon2id derivation per file (v3 blocks) and the setting that selects it.

Before, every 64 KiB block ran its own Argon2id (64 MiB, 3 passes, ~85 ms) on
the event loop. v3 derives once per file and authenticates each block's index.
The older per-block format (v2) stays readable and selectable.
"""
from __future__ import annotations

import asyncio
import os
import threading

import httpx
import pytest
from cryptography.exceptions import InvalidTag

from picard import crypto, web
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.config import (
    DEFAULT_BLOCK_KDF,
    PicardConfig,
    block_kdf_per_file,
    load_config,
)
from picard.crypto import KeyMemo, decrypt, encrypt, new_file_key
from picard.index import Index
from picard.keys import KeyRing, load_master_key
from picard.orchestrator import Orchestrator

PP = "pw"


class MemAdapter(Adapter):
    def __init__(self, name="mem", max_chunk=4096):
        self.name, self.max_chunk = name, max_chunk
        self.store: dict[str, str] = {}
        self._n = 0

    def profile(self):
        return AdapterProfile(
            name=self.name, max_chunk_bytes=self.max_chunk, persistent=True,
            ordered=False, rate_limit_per_min=10**6,
        )

    async def write_chunk(self, s):
        self._n += 1
        loc = f"mem://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name=self.name, location=loc)

    async def read_chunk(self, ref):
        return self.store[ref.location]

    async def delete_chunk(self, ref):
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


def make(per_file=True, adapter=None, index=None, key_ring=None, block_size=1024):
    idx = index or Index(":memory:")
    ad = adapter or MemAdapter()
    orch = Orchestrator(
        [ad], idx, block_size=block_size, per_file_kdf=per_file, key_ring=key_ring,
    )
    return orch, idx, ad


def swap_blocks_and_forge_headers(idx, ad, path="/f"):
    """Swap blocks 0 and 1 in the index, then rewrite the chunk headers to match.

    A header that names the wrong block is already caught by reassemble(), so an
    attacker who wants the swap to get further has to forge it as well. This
    leaves only the cryptography (and the plaintext hash) to notice.
    """
    m = idx.get_manifest_by_path(path)
    b0, b1 = sorted(m.blocks, key=lambda b: b.block_index)
    b0.chunks, b1.chunks = b1.chunks, b0.chunks
    b0.digest, b1.digest = b1.digest, b0.digest
    for blk in (b0, b1):
        for c in blk.chunks:
            parts = ad.store[c.location].split(":")
            parts[3] = str(blk.block_index)
            ad.store[c.location] = ":".join(parts)
    idx.save_manifest(m)


@pytest.fixture
def argon_calls(monkeypatch):
    """Count real Argon2id derivations and record which threads ran them."""
    calls = {"n": 0, "threads": []}
    real = crypto.hash_secret_raw

    def counting(*a, **kw):
        calls["n"] += 1
        calls["threads"].append(threading.current_thread())
        return real(*a, **kw)

    monkeypatch.setattr(crypto, "hash_secret_raw", counting)
    return calls


# --- the blob format ------------------------------------------------------------


class TestV3Blobs:
    def test_roundtrip_and_header(self):
        fk = new_file_key(PP)
        blob = encrypt(b"hello", PP, file_key=fk, block_index=3)
        assert blob[0] == 3 and blob[1] == 1
        assert blob[2:18] == fk.salt
        assert decrypt(blob, PP, block_index=3) == b"hello"

    def test_all_blocks_of_a_file_share_a_salt_but_not_a_nonce(self):
        fk = new_file_key(PP)
        blobs = [encrypt(b"x", PP, file_key=fk, block_index=i) for i in range(50)]
        assert len({b[2:18] for b in blobs}) == 1
        assert len({b[18:30] for b in blobs}) == 50

    def test_different_files_get_different_salts(self):
        assert new_file_key(PP).salt != new_file_key(PP).salt

    def test_block_index_is_authenticated(self):
        fk = new_file_key(PP)
        blob = encrypt(b"block three", PP, file_key=fk, block_index=3)
        with pytest.raises(InvalidTag):
            decrypt(blob, PP, block_index=4)

    def test_blocks_cannot_be_swapped(self):
        fk = new_file_key(PP)
        b0 = encrypt(b"zero", PP, file_key=fk, block_index=0)
        b1 = encrypt(b"one", PP, file_key=fk, block_index=1)
        with pytest.raises(InvalidTag):
            decrypt(b1, PP, block_index=0)
        with pytest.raises(InvalidTag):
            decrypt(b0, PP, block_index=1)

    def test_wrong_passphrase_fails(self):
        blob = encrypt(b"x", PP, file_key=new_file_key(PP), block_index=0)
        with pytest.raises(InvalidTag):
            decrypt(blob, "other", block_index=0)

    def test_tampering_fails(self):
        blob = bytearray(encrypt(b"payload", PP, file_key=new_file_key(PP), block_index=0))
        blob[-1] ^= 1
        with pytest.raises(InvalidTag):
            decrypt(bytes(blob), PP, block_index=0)

    def test_file_key_needs_a_block_index(self):
        with pytest.raises(ValueError):
            encrypt(b"x", PP, file_key=new_file_key(PP))
        with pytest.raises(ValueError):
            encrypt(b"x", PP, file_key=new_file_key(PP), block_index=-1)

    def test_v3_without_block_index_explains_itself(self):
        blob = encrypt(b"x", PP, file_key=new_file_key(PP), block_index=0)
        with pytest.raises(ValueError, match="block_index"):
            decrypt(blob, PP)

    def test_older_formats_still_decrypt(self):
        v2 = encrypt(b"old block", PP)
        assert v2[0] == 2
        assert decrypt(v2, PP) == b"old block"
        assert decrypt(v2, PP, block_index=7) == b"old block"  # index ignored for v2
        legacy = crypto._HEADER_LEGACY.pack(*(os.urandom(16), os.urandom(12)))
        dk, cipher = crypto.derive_key(PP, salt=legacy[:16])
        legacy += cipher.encrypt(legacy[16:28], b"legacy", None)
        assert decrypt(legacy, PP) == b"legacy"

    def test_legacy_blob_that_looks_like_v3_still_decrypts(self):
        salt = bytes([3, 1]) + os.urandom(14)
        nonce = os.urandom(12)
        dk, cipher = crypto.derive_key(PP, salt=salt)
        blob = salt + nonce + cipher.encrypt(nonce, b"unlucky salt", None)
        assert decrypt(blob, PP, block_index=0) == b"unlucky salt"

    def test_encrypt_without_file_key_is_unchanged(self):
        assert encrypt(b"x", PP)[0] == 2


class TestKeyMemo:
    def test_derives_once_per_salt_even_under_contention(self, argon_calls):
        memo = KeyMemo()
        salt = os.urandom(16)
        ciphers = []
        barrier = threading.Barrier(8)

        def worker():
            barrier.wait()
            ciphers.append(memo.cipher_for(PP, salt))

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert argon_calls["n"] == 1
        assert all(c is ciphers[0] for c in ciphers)

    def test_distinct_salts_each_derive(self, argon_calls):
        memo = KeyMemo()
        memo.cipher_for(PP, os.urandom(16))
        memo.cipher_for(PP, os.urandom(16))
        assert argon_calls["n"] == 2


# --- through the orchestrator ------------------------------------------------------


@pytest.mark.asyncio
class TestOrchestrator:
    async def test_one_derivation_to_write_and_one_to_read(self, argon_calls):
        orch, _, _ = make(per_file=True)
        data = os.urandom(1024 * 20)  # 20 blocks
        await orch.put("/f", data, PP)
        assert argon_calls["n"] == 1
        assert await orch.get("/f", PP) == data
        assert argon_calls["n"] == 2

    async def test_per_block_mode_derives_every_time(self, argon_calls):
        orch, _, _ = make(per_file=False)
        data = os.urandom(1024 * 6)
        await orch.put("/f", data, PP)
        assert argon_calls["n"] == 6
        assert await orch.get("/f", PP) == data
        assert argon_calls["n"] == 12

    async def test_put_stream_and_range_reads_use_one_key(self, argon_calls):
        orch, _, _ = make(per_file=True)

        async def gen():
            for _ in range(10):
                yield os.urandom(1024)

        m = await orch.put_stream("/s", gen(), PP)
        assert argon_calls["n"] == 1
        await orch.read_range("/s", 500, 4000, PP)
        got = b"".join([c async for c in orch.get_stream("/s", PP)])
        assert len(got) == m.original_size
        assert argon_calls["n"] == 3  # +1 per read operation

    async def test_stored_blocks_carry_the_expected_version(self):
        for per_file, version in ((True, 3), (False, 2)):
            orch, idx, ad = make(per_file=per_file)
            await orch.put("/f", os.urandom(2500), PP)
            m = idx.get_manifest_by_path("/f")
            from picard.chunker import Chunk, reassemble
            for block in m.blocks:
                chunks = [Chunk.decode(ad.store[c.location]) for c in block.chunks]
                assert reassemble(chunks)[0] == version

    @pytest.mark.parametrize("write_per_file", [True, False])
    async def test_either_reader_opens_either_format(self, write_per_file):
        shared_idx, shared_ad = Index(":memory:"), MemAdapter()
        writer, _, _ = make(per_file=write_per_file, adapter=shared_ad, index=shared_idx)
        data = os.urandom(3000)
        await writer.put("/f", data, PP)
        for reader_per_file in (True, False):
            reader, _, _ = make(per_file=reader_per_file, adapter=shared_ad, index=shared_idx)
            assert await reader.get("/f", PP) == data

    async def test_switching_the_setting_mid_life_keeps_every_version_readable(self):
        orch, _, _ = make(per_file=False)
        await orch.put("/f", b"written with the old format " * 80, PP)
        orch.set_per_file_kdf(True)
        await orch.put("/f", b"written with the new format " * 80, PP)
        assert await orch.get_version("/f", 1, PP) == b"written with the old format " * 80
        assert await orch.get_version("/f", 2, PP) == b"written with the new format " * 80
        orch.set_per_file_kdf(False)
        assert await orch.get("/f", PP) == b"written with the new format " * 80

    async def test_copies_and_rollbacks_stay_readable(self):
        orch, _, _ = make(per_file=True)
        data = os.urandom(3000)
        await orch.put("/a", data, PP)
        await orch.cp("/a", "/b")
        await orch.rm("/a")
        assert await orch.get("/b", PP) == data

    async def test_wrong_passphrase_fails_for_both_formats(self):
        for per_file in (True, False):
            orch, _, _ = make(per_file=per_file)
            await orch.put("/f", b"secret" * 300, PP)
            with pytest.raises(Exception):
                await orch.get("/f", "wrong")

    async def test_empty_and_tiny_files(self):
        for per_file in (True, False):
            orch, _, _ = make(per_file=per_file)
            await orch.put("/empty", b"", PP)
            await orch.put("/one", b"x", PP)
            assert await orch.get("/empty", PP) == b""
            assert await orch.get("/one", PP) == b"x"

    async def test_reordered_blocks_are_rejected_in_v3(self):
        orch, idx, ad = make(per_file=True)
        await orch.put("/f", os.urandom(2048), PP)  # two blocks
        swap_blocks_and_forge_headers(idx, ad)
        with pytest.raises(InvalidTag):
            await orch.get("/f", PP)

    async def test_reordered_blocks_in_the_old_format_are_only_caught_by_the_hash(self):
        orch, idx, ad = make(per_file=False)
        await orch.put("/f", os.urandom(2048), PP)
        swap_blocks_and_forge_headers(idx, ad)
        with pytest.raises(ValueError, match="hash"):
            await orch.get("/f", PP)

    @pytest.mark.parametrize("per_file", [True, False])
    async def test_unforged_swap_is_caught_by_the_chunk_header(self, per_file):
        orch, idx, ad = make(per_file=per_file)
        await orch.put("/f", os.urandom(2048), PP)
        m = idx.get_manifest_by_path("/f")
        b0, b1 = sorted(m.blocks, key=lambda b: b.block_index)
        b0.chunks, b1.chunks = b1.chunks, b0.chunks
        b0.digest, b1.digest = b1.digest, b0.digest
        idx.save_manifest(m)
        with pytest.raises(ValueError, match="expected"):
            await orch.get("/f", PP)

    async def test_crypto_runs_off_the_event_loop_in_both_modes(self, argon_calls):
        main = threading.current_thread()
        for per_file in (True, False):
            argon_calls["threads"].clear()
            orch, _, _ = make(per_file=per_file)
            await orch.put("/f", os.urandom(3000), PP)
            await orch.get("/f", PP)
            assert argon_calls["threads"], "expected some Argon2id runs"
            assert main not in argon_calls["threads"], f"per_file={per_file} blocked the loop"

    async def test_loop_stays_responsive_while_deriving(self):
        orch, _, _ = make(per_file=False)
        ticks = []

        async def ticker():
            while True:
                ticks.append(asyncio.get_running_loop().time())
                await asyncio.sleep(0.005)

        task = asyncio.create_task(ticker())
        await orch.put("/f", os.urandom(1024 * 6), PP)
        task.cancel()
        gaps = [b - a for a, b in zip(ticks, ticks[1:])]
        # Six inline derivations used to stall the loop for ~0.5 s in one go.
        assert gaps and max(gaps) < 0.4

    async def test_concurrent_old_format_derivations_are_bounded(self, monkeypatch):
        active = {"now": 0, "peak": 0}
        lock = threading.Lock()
        real = crypto.hash_secret_raw

        def watching(*a, **kw):
            with lock:
                active["now"] += 1
                active["peak"] = max(active["peak"], active["now"])
            try:
                return real(*a, **kw)
            finally:
                with lock:
                    active["now"] -= 1

        monkeypatch.setattr(crypto, "hash_secret_raw", watching)
        orch, _, _ = make(per_file=False)
        await orch.put("/f", os.urandom(1024 * 12), PP)
        assert active["peak"] <= 2


@pytest.mark.asyncio
class TestChunkSizeWithKeyRing:
    def _ring(self):
        return KeyRing(load_master_key(passphrase="master"))

    async def test_chunks_fit_the_adapter_limit(self):
        ad = MemAdapter(max_chunk=700)
        orch, _, _ = make(adapter=ad, key_ring=self._ring())
        data = os.urandom(3000)
        await orch.put("/f", data, PP)
        assert max(len(v) for v in ad.store.values()) <= 700
        assert await orch.get("/f", PP) == data

    async def test_unsealed_chunks_use_the_whole_limit(self):
        ad = MemAdapter(max_chunk=700)
        orch, _, _ = make(adapter=ad)
        await orch.put("/f", os.urandom(3000), PP)
        sizes = [len(v) for v in ad.store.values()]
        assert max(sizes) <= 700 and max(sizes) > 600

    async def test_adapter_too_small_for_sealed_chunks_is_a_clear_error(self):
        ad = MemAdapter(max_chunk=120)
        orch, _, _ = make(adapter=ad, key_ring=self._ring())
        with pytest.raises(ValueError, match="too small"):
            await orch.put("/f", os.urandom(500), PP)
        assert ad.store == {}


# --- the setting -------------------------------------------------------------------


class TestSetting:
    def _write(self, tmp_path, body):
        path = tmp_path / "config.toml"
        path.write_text(body, encoding="utf-8")
        return path

    def test_default_is_per_file(self, tmp_path):
        assert DEFAULT_BLOCK_KDF == "per-file"
        assert PicardConfig().block_kdf == "per-file"
        assert load_config(tmp_path / "missing.toml").block_kdf == "per-file"
        cfg = load_config(self._write(tmp_path, "[general]\nblock_size = 65536\n"))
        assert cfg.block_kdf == "per-file"

    def test_old_format_can_be_selected(self, tmp_path):
        cfg = load_config(self._write(tmp_path, '[general]\nblock_kdf = "per-block"\n'))
        assert cfg.block_kdf == "per-block"
        assert block_kdf_per_file(cfg) is False

    def test_invalid_value_is_rejected(self, tmp_path):
        with pytest.raises(ValueError, match="block_kdf"):
            load_config(self._write(tmp_path, '[general]\nblock_kdf = "fast"\n'))

    def test_environment_overrides_the_file(self, monkeypatch):
        cfg = PicardConfig(block_kdf="per-file")
        monkeypatch.setenv("PICARD_BLOCK_KDF", "per-block")
        assert block_kdf_per_file(cfg) is False
        monkeypatch.setenv("PICARD_BLOCK_KDF", "per-file")
        assert block_kdf_per_file(PicardConfig(block_kdf="per-block")) is True
        monkeypatch.setenv("PICARD_BLOCK_KDF", "nonsense")  # ignored
        assert block_kdf_per_file(PicardConfig(block_kdf="per-block")) is False

    def test_unreadable_config_falls_back_to_the_default(self, monkeypatch, tmp_path):
        monkeypatch.delenv("PICARD_BLOCK_KDF", raising=False)
        bad = self._write(tmp_path, '[general]\nblock_kdf = "nope"\n')
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", bad)
        assert block_kdf_per_file() is True

    def test_new_config_template_documents_it(self, tmp_path):
        from picard.config import init_config
        path = init_config(tmp_path / "config.toml")
        text = path.read_text(encoding="utf-8")
        assert 'block_kdf = "per-file"' in text
        assert load_config(path).block_kdf == "per-file"


@pytest.mark.asyncio
class TestSettingThroughTheDashboard:
    @pytest.fixture
    def cfg_path(self, tmp_path, monkeypatch):
        path = tmp_path / "config.toml"
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", path)
        monkeypatch.setattr("picard.web.DEFAULT_CONFIG_PATH", path)
        monkeypatch.delenv("PICARD_BLOCK_KDF", raising=False)
        return path

    @pytest.fixture
    def api(self):
        transport = httpx.ASGITransport(app=web.app, client=("127.0.0.1", 40001))
        return httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8471",
            headers={"X-Picard-Token": web._AUTH_TOKEN, "Origin": "http://127.0.0.1:8471"},
        )

    async def test_get_reports_the_default(self, api, cfg_path):
        r = await api.get("/api/config")
        assert r.status_code == 200 and r.json()["block_kdf"] == "per-file"

    async def test_post_saves_and_reloads(self, api, cfg_path):
        r = await api.post("/api/config", json={"block_kdf": "per-block"})
        assert r.status_code == 200
        assert 'block_kdf = "per-block"' in cfg_path.read_text(encoding="utf-8")
        assert (await api.get("/api/config")).json()["block_kdf"] == "per-block"
        await api.post("/api/config", json={"block_kdf": "per-file"})
        assert (await api.get("/api/config")).json()["block_kdf"] == "per-file"

    @pytest.mark.parametrize("bad", ["fast", "", None, 3, ["per-file"]])
    async def test_post_rejects_unknown_values(self, api, cfg_path, bad):
        r = await api.post("/api/config", json={"block_kdf": bad})
        assert r.status_code == 400

    async def test_other_settings_survive_saving_it(self, api, cfg_path):
        await api.post("/api/config", json={"block_size": 4096})
        await api.post("/api/config", json={"block_kdf": "per-block"})
        cfg = load_config(cfg_path)
        assert cfg.block_size == 4096 and cfg.block_kdf == "per-block"

    async def test_change_applies_to_the_running_orchestrator(self, api, cfg_path, monkeypatch):
        orch, _, _ = make(per_file=True)
        monkeypatch.setattr(web, "_orch", orch)
        await api.post("/api/config", json={"block_kdf": "per-block"})
        assert orch._per_file_kdf is False
        await api.post("/api/config", json={"block_kdf": "per-file"})
        assert orch._per_file_kdf is True

    async def test_ui_exposes_the_control(self):
        html = (web.Path(web.__file__).parent / "ui.html").read_text(encoding="utf-8")
        assert 'id="cfg-block-kdf"' in html
        assert "block_kdf: document.getElementById('cfg-block-kdf').value" in html
