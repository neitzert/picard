"""Key rotation: new chunks use a fresh sub-key, old chunks stay readable.

KeyRing.rotate() used to bump a number nobody read: the orchestrator always
asked for version 1 and the envelope did not say which key sealed it.
"""
from __future__ import annotations

import os

import pytest
from typer.testing import CliRunner

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.envelope import (
    ENVELOPE_OVERHEAD,
    ENVELOPE_OVERHEAD_KEYED,
    MAX_ENVELOPE_OVERHEAD,
    envelope_key_version,
    extract_correlation_tag,
    seal,
    unseal,
)
from picard.index import Index
from picard.keys import KeyRing, derive_sub_key, load_master_key
from picard.orchestrator import Orchestrator

PP = "pw"
ENCODED = "PCHK:1:m1:0:0:1:dGVzdA=="


# one master key for the whole module: a second KeyRing built from the same passphrase must
# derive the same sub-keys, as it does in a new process now that the salt is stored
MASTER = load_master_key(passphrase="master")


def ring():
    return KeyRing(MASTER)


class MemAdapter(Adapter):
    def __init__(self, name="mem", max_chunk=4096):
        self.name, self.max_chunk = name, max_chunk
        self.store: dict[str, str] = {}
        self._n = 0

    def profile(self):
        return AdapterProfile(name=self.name, max_chunk_bytes=self.max_chunk, persistent=True,
                              ordered=False, rate_limit_per_min=10**6)

    async def write_chunk(self, s):
        self._n += 1
        loc = f"mem://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name=self.name, location=loc)

    async def read_chunk(self, ref):
        return self.store[ref.location]

    async def delete_chunk(self, ref):
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, mid):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


class TestEnvelopeVersions:
    def test_version_one_is_byte_compatible_with_before(self):
        sk = derive_sub_key(load_master_key(passphrase="master"), "a", 1)
        env = seal(ENCODED, sk, "m1")
        assert env[0] == 1
        assert len(env) == ENVELOPE_OVERHEAD + len(ENCODED)
        assert envelope_key_version(env) == 1
        assert unseal(env, sk) == ENCODED

    @pytest.mark.parametrize("version", [2, 3, 255, 256, 65535])
    def test_later_versions_record_themselves(self, version):
        sk = derive_sub_key(load_master_key(passphrase="master"), "a", version)
        env = seal(ENCODED, sk, "m1")
        assert env[0] == 2
        assert len(env) == ENVELOPE_OVERHEAD_KEYED + len(ENCODED)
        assert envelope_key_version(env) == version
        assert unseal(env, sk) == ENCODED

    def test_wrong_key_version_is_refused_with_a_clear_message(self):
        mk = load_master_key(passphrase="master")
        env = seal(ENCODED, derive_sub_key(mk, "a", 3), "m1")
        with pytest.raises(ValueError, match="key version 3"):
            unseal(env, derive_sub_key(mk, "a", 1))
        with pytest.raises(ValueError, match="key version 3"):
            unseal(env, derive_sub_key(mk, "a", 2))

    def test_versions_are_independent_keys(self):
        mk = load_master_key(passphrase="master")
        assert derive_sub_key(mk, "a", 1).key != derive_sub_key(mk, "a", 2).key

    def test_version_out_of_range_is_rejected(self):
        mk = load_master_key(passphrase="master")
        with pytest.raises(ValueError, match="range"):
            seal(ENCODED, derive_sub_key(mk, "a", 65536), "m1")
        with pytest.raises(ValueError, match="range"):
            seal(ENCODED, derive_sub_key(mk, "a", 0), "m1")

    def test_correlation_tag_is_found_in_both_formats(self):
        mk = load_master_key(passphrase="master")
        for version in (1, 2, 7):
            sk = derive_sub_key(mk, "a", version)
            env = seal(ENCODED, sk, "m1")
            from picard.keys import derive_correlation_tag
            assert extract_correlation_tag(env) == derive_correlation_tag(sk, "m1")

    def test_tampering_with_the_version_field_fails(self):
        mk = load_master_key(passphrase="master")
        env = bytearray(seal(ENCODED, derive_sub_key(mk, "a", 2), "m1"))
        env[2] ^= 1  # claim version 3
        with pytest.raises(Exception):
            unseal(bytes(env), derive_sub_key(mk, "a", 3))

    def test_truncated_and_unknown_envelopes(self):
        mk = load_master_key(passphrase="master")
        sk = derive_sub_key(mk, "a", 2)
        env = seal(ENCODED, sk, "m1")
        with pytest.raises(ValueError):
            unseal(env[:ENVELOPE_OVERHEAD_KEYED - 1], sk)
        with pytest.raises(ValueError, match="unsupported"):
            unseal(b"\x09" + env[1:], sk)
        with pytest.raises(ValueError):
            envelope_key_version(b"\x02\x00")

    def test_max_overhead_constant(self):
        assert MAX_ENVELOPE_OVERHEAD == ENVELOPE_OVERHEAD_KEYED


class TestKeyRing:
    def test_current_sub_key_follows_rotation(self):
        r = ring()
        assert r.current_version("a") == 1 and r.current_sub_key("a").version == 1
        r.rotate("a")
        assert r.current_version("a") == 2 and r.current_sub_key("a").version == 2
        assert r.current_version("b") == 1  # other adapters unaffected

    def test_old_versions_are_still_derivable(self):
        r = ring()
        v1 = r.get_sub_key("a", 1).key
        r.rotate("a")
        assert r.get_sub_key("a", 1).key == v1


class TestIndexPersistence:
    def test_rotate_key_version_counts_up_and_persists(self, tmp_path):
        db = tmp_path / "i.db"
        idx = Index(db)
        assert idx.get_key_versions() == {}
        assert idx.rotate_key_version("a") == 2
        assert idx.rotate_key_version("a") == 3
        assert idx.rotate_key_version("b") == 2
        idx.close()
        assert Index(db).get_key_versions() == {"a": 3, "b": 2}

    def test_encrypted_index_keeps_it_without_close(self, tmp_path):
        db = tmp_path / "i.db"
        Index(db, passphrase="ipp").rotate_key_version("a")
        assert Index(db, passphrase="ipp").get_key_versions() == {"a": 2}


@pytest.mark.asyncio
class TestOrchestrator:
    def make(self, idx=None, ad=None, kr=None):
        idx = idx or Index(":memory:")
        ad = ad or MemAdapter()
        kr = kr or ring()
        return Orchestrator([ad], idx, block_size=1024, key_ring=kr), idx, ad, kr

    def versions_on_disk(self, ad):
        return sorted({envelope_key_version(bytes.fromhex(v)) for v in ad.store.values()})

    async def test_new_writes_use_the_new_key_and_old_data_still_reads(self):
        orch, idx, ad, kr = self.make()
        old = os.urandom(2500)
        await orch.put("/old", old, PP)
        assert self.versions_on_disk(ad) == [1]
        assert orch.rotate_key("mem") == 2
        new = os.urandom(2500)
        await orch.put("/new", new, PP)
        assert self.versions_on_disk(ad) == [1, 2]
        assert await orch.get("/old", PP) == old
        assert await orch.get("/new", PP) == new

    async def test_several_rotations(self):
        orch, idx, ad, kr = self.make()
        files = {}
        for i in range(4):
            files[f"/f{i}"] = os.urandom(1500)
            await orch.put(f"/f{i}", files[f"/f{i}"], PP)
            if i < 3:
                orch.rotate_key("mem")
        assert self.versions_on_disk(ad) == [1, 2, 3, 4]
        for path, data in files.items():
            assert await orch.get(path, PP) == data

    async def test_rotation_survives_a_restart(self):
        idx, ad = Index(":memory:"), MemAdapter()
        orch, _, _, _ = self.make(idx, ad)
        orch.rotate_key("mem")
        orch.rotate_key("mem")
        orch2, _, _, _ = self.make(idx, ad, ring())  # a fresh process: new KeyRing, same index
        await orch2.put("/after", os.urandom(1500), PP)
        assert self.versions_on_disk(ad) == [3]

    async def test_another_process_rotating_is_picked_up(self):
        idx, ad = Index(":memory:"), MemAdapter()
        orch, _, _, _ = self.make(idx, ad)
        await orch.put("/a", os.urandom(1200), PP)
        idx.rotate_key_version("mem")  # `picard rotate-key` in another process
        await orch.put("/b", os.urandom(1200), PP)
        assert self.versions_on_disk(ad) == [1, 2]

    async def test_other_adapters_are_not_rotated(self):
        idx = Index(":memory:")
        a, b = MemAdapter("a"), MemAdapter("b")
        orch = Orchestrator([a, b], idx, block_size=1024, key_ring=ring())
        orch.rotate_key("a")
        await orch.put("/f", os.urandom(4000), PP)
        assert self.versions_on_disk(a) == [2]
        assert self.versions_on_disk(b) == [1]
        assert len(await orch.get("/f", PP)) == 4000

    async def test_errors(self):
        orch, _, _, _ = self.make()
        with pytest.raises(LookupError):
            orch.rotate_key("nope")
        plain = Orchestrator([MemAdapter()], Index(":memory:"))
        with pytest.raises(ValueError, match="key ring"):
            plain.rotate_key("mem")

    async def test_rotated_chunks_fit_the_adapter_limit(self):
        ad = MemAdapter(max_chunk=700)
        orch, _, _, _ = self.make(ad=ad)
        orch.rotate_key("mem")
        data = os.urandom(3000)
        await orch.put("/f", data, PP)
        assert max(len(v) for v in ad.store.values()) <= 700
        assert await orch.get("/f", PP) == data

    async def test_verify_reads_every_version(self):
        orch, _, ad, _ = self.make()
        await orch.put("/a", os.urandom(2000), PP)
        orch.rotate_key("mem")
        await orch.put("/b", os.urandom(2000), PP)
        assert (await orch.verify("/a"))["ok"] and (await orch.verify("/b"))["ok"]

    async def test_copies_and_rollbacks_across_a_rotation(self):
        orch, _, ad, _ = self.make()
        data = os.urandom(2000)
        await orch.put("/a", data, PP)
        orch.rotate_key("mem")
        await orch.cp("/a", "/b")
        await orch.rm("/a")
        assert await orch.get("/b", PP) == data


class TestCli:
    def test_rotate_key_command(self, tmp_path):
        from picard.cli import app
        db = tmp_path / "idx.db"
        runner = CliRunner()
        r = runner.invoke(app, ["rotate-key", "dns-primary", "--db", str(db)])
        assert r.exit_code == 0, r.output
        assert "key version 2" in r.output
        r = runner.invoke(app, ["rotate-key", "dns-primary", "--db", str(db)])
        assert "key version 3" in r.output
        assert Index(db).get_key_versions() == {"dns-primary": 3}
