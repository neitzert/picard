"""Nostr addressable event adapter -- stores chunks as NIP-33 kind-30001 events.

Each chunk is published as a parameterized replaceable event (kind 30001)
tagged with ["d", token] and ["picard", manifest_id]. The d-tag makes it
addressable by coordinate, enabling targeted lookup.

Requires: pip install picard-store[nostr]
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nostr-addressable-event"
_API_DOCS_URL  = "https://github.com/nostr-protocol/nostr"
_API_VERSION   = "NIP-33"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8d15178be9587683"
_AUTH_TYPE     = "none"
_P  = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_N  = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_Gx = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
_Gy = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8


def _ec_add(P, Q):
    if P is None: return Q
    if Q is None: return P
    px, py = P; qx, qy = Q
    if px == qx:
        if py != qy: return None
        lam = (3 * px * px * pow(2 * py, _P - 2, _P)) % _P
    else:
        lam = ((qy - py) * pow(qx - px, _P - 2, _P)) % _P
    x = (lam * lam - px - qx) % _P
    return (x, (lam * (px - x) - py) % _P)


def _ec_mul(k, P):
    R = None
    while k:
        if k & 1: R = _ec_add(R, P)
        P = _ec_add(P, P)
        k >>= 1
    return R


def _pubkey_from_privkey(privkey_hex: str) -> str:
    P = _ec_mul(int(privkey_hex, 16), (_Gx, _Gy))
    return format(P[0], "064x")


def _sign_event(ev: dict, privkey_hex: str) -> str:
    k = int(privkey_hex, 16)
    serialized = json.dumps(
        [0, ev["pubkey"], ev["created_at"], ev["kind"], ev["tags"], ev["content"]],
        separators=(",", ":"), ensure_ascii=False,
    ).encode()
    msg = hashlib.sha256(serialized).digest()
    ev["id"] = msg.hex()
    import hmac as _hmac
    pb = k.to_bytes(32, "big")
    K = b"\x00" * 32; V = b"\x01" * 32
    K = _hmac.new(K, V + b"\x00" + pb + msg, hashlib.sha256).digest()
    V = _hmac.new(K, V, hashlib.sha256).digest()
    K = _hmac.new(K, V + b"\x01" + pb + msg, hashlib.sha256).digest()
    V = _hmac.new(K, V, hashlib.sha256).digest()
    nonce = int.from_bytes(_hmac.new(K, V, hashlib.sha256).digest(), "big") % _N
    P = _ec_mul(k, (_Gx, _Gy))
    R = _ec_mul(nonce, (_Gx, _Gy))
    rx = R[0]
    e = int(hashlib.sha256(rx.to_bytes(32, "big") + P[0].to_bytes(32, "big") + msg).hexdigest(), 16) % _N
    s = (nonce + e * k) % _N
    return format(rx, "064x") + format(s, "064x")


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NostrAddressableEventAdapter(Adapter):
    """Stores chunks as Nostr NIP-33 addressable events (kind 30001)."""

    def __init__(self, *, relay_url: str = "", privkey_hex: str = "") -> None:
        self._relay_url = relay_url
        self._privkey = privkey_hex
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=4096, persistent=True, ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "nostr-relay-url,privkey-hex",
                  "substrate": "nostr-addressable-event"},
        )

    async def _publish_event(self, ev: dict) -> None:
        session = await self._get_session()
        import aiohttp
        async with session.ws_connect(self._relay_url) as ws:
            await ws.send_json(["EVENT", ev])
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    data = json.loads(msg.data)
                    if isinstance(data, list) and data[0] in ("OK", "NOTICE"):
                        break

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        pubkey = _pubkey_from_privkey(self._privkey)
        ev = {"pubkey": pubkey, "created_at": int(time.time()), "kind": 30001,
              "tags": [["d", token], ["picard", manifest_id]], "content": encoded_chunk}
        ev["sig"] = _sign_event(ev, self._privkey)
        await self._publish_event(ev)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "event_id": ev["id"],
                                                    "pubkey": pubkey, "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        sub_id = uuid.uuid4().hex[:8]
        import aiohttp
        async with session.ws_connect(self._relay_url) as ws:
            await ws.send_json(["REQ", sub_id, {"kinds": [30001],
                                                  "authors": [loc["pubkey"]],
                                                  "#d": [loc["token"]]}])
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    data = json.loads(msg.data)
                    if isinstance(data, list) and data[0] == "EVENT" and data[1] == sub_id:
                        chunk = data[2].get("content", "")
                        self._reg[loc["token"]] = chunk
                        return chunk
                    if isinstance(data, list) and data[0] == "EOSE":
                        break
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            pubkey = _pubkey_from_privkey(self._privkey)
            del_ev = {"pubkey": pubkey, "created_at": int(time.time()), "kind": 5,
                      "tags": [["a", f"30001:{pubkey}:{loc['token']}"]],
                      "content": ""}
            del_ev["sig"] = _sign_event(del_ev, self._privkey)
            await self._publish_event(del_ev)
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            sub_id = uuid.uuid4().hex[:8]
            pubkey = _pubkey_from_privkey(self._privkey)
            import aiohttp
            async with session.ws_connect(self._relay_url) as ws:
                await ws.send_json(["REQ", sub_id, {"kinds": [30001], "authors": [pubkey],
                                                      "#picard": [manifest_id]}])
                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        data = json.loads(msg.data)
                        if isinstance(data, list) and data[0] == "EVENT" and data[1] == sub_id:
                            ev = data[2]
                            tok = next((t[1] for t in ev.get("tags", []) if t[0] == "d"), None)
                            if tok and tok not in seen:
                                seen.add(tok)
                                self._reg[tok] = ev.get("content", "")
                                refs.append(StoredChunkRef(adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "event_id": ev["id"],
                                                          "pubkey": pubkey, "manifest": manifest_id})))
                        if isinstance(data, list) and data[0] == "EOSE":
                            break
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id and tok not in seen:
                seen.add(tok)
                pubkey = _pubkey_from_privkey(self._privkey)
                refs.append(StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": tok, "event_id": "", "pubkey": pubkey,
                                          "manifest": manifest_id})))
        return refs

    async def health_check(self) -> bool:
        if not self._relay_url or not self._privkey:
            return False
        try:
            session = await self._get_session()
            import aiohttp
            async with session.ws_connect(self._relay_url) as ws:
                return not ws.closed
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
