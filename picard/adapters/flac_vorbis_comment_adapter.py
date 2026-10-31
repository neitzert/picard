"""FLAC Vorbis comment adapter -- stores chunks in FLAC VORBIS_COMMENT metadata.

Uses mutagen for FLAC tag manipulation. Creates a minimal FLAC file with
a custom PICARD tag.
Carrier files: ~/.picard/stego/flac-vorbis/.
"""
from __future__ import annotations

import json
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "flac-vorbis"
_STORE = Path.home() / ".picard" / "stego" / "flac-vorbis"

# Minimal FLAC stream: STREAMINFO (required) + VORBIS_COMMENT
# FLAC magic + STREAMINFO block
_FLAC_MAGIC = b"fLaC"
_STREAMINFO = bytes([
    0x80, 0x00, 0x00, 0x22,  # last-metadata-block=1, type=0 (STREAMINFO), length=34
    0x00, 0x12, 0x00, 0x12,  # min/max blocksize = 18
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00,  # min/max framesize = 0
    # sample rate 44100 (0xAC44), channels 1, bits/sample 16-1=15, total samples
    0x0A, 0xC4, 0x42, 0xF0, 0x00, 0x00, 0x00, 0x00, 0x00,
    # MD5 signature (16 bytes zero)
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00,  # padding
])


def _make_vorbis_comment_block(tags: dict, last: bool = True) -> bytes:
    vendor = b"picard"
    comments = []
    for k, v in tags.items():
        comment = f"{k}={v}".encode("utf-8")
        comments.append(struct.pack("<I", len(comment)) + comment)
    body = (
        struct.pack("<I", len(vendor)) + vendor
        + struct.pack("<I", len(comments))
        + b"".join(comments)
    )
    block_type = 0x84 if last else 0x04  # type 4 = VORBIS_COMMENT
    length = len(body)
    header = bytes([block_type]) + struct.pack(">I", length)[1:]  # 3-byte length
    return header + body


def _extract_vorbis_comment(data: bytes, key: str) -> str:
    # Find VORBIS_COMMENT block (type 4)
    pos = 4  # skip fLaC magic
    while pos < len(data):
        block_header = data[pos:pos+4]
        if len(block_header) < 4:
            break
        block_type = block_header[0] & 0x7F
        last = bool(block_header[0] & 0x80)
        length = struct.unpack(">I", b"\x00" + block_header[1:4])[0]
        if block_type == 4:
            body = data[pos+4:pos+4+length]
            vendor_len = struct.unpack_from("<I", body, 0)[0]
            body = body[4 + vendor_len:]
            count = struct.unpack_from("<I", body, 0)[0]
            body = body[4:]
            for _ in range(count):
                clen = struct.unpack_from("<I", body, 0)[0]
                comment = body[4:4+clen].decode("utf-8")
                body = body[4+clen:]
                if comment.upper().startswith(f"{key.upper()}="):
                    return comment[len(key)+1:]
            break
        pos += 4 + length
        if last:
            break
    raise KeyError(f"tag {key} not found in FLAC vorbis comments")


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class FlacVorbisCommentAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "flac-vorbis-comment-tag"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.flac"
        comment_block = _make_vorbis_comment_block(
            {"PICARD": encoded_chunk, "PICARD_MANIFEST": manifest_id},
            last=True,
        )
        # Patch STREAMINFO to not be last (clear last-block bit)
        si = bytearray(_STREAMINFO)
        si[0] = si[0] & 0x7F  # clear last-metadata-block bit
        path.write_bytes(_FLAC_MAGIC + bytes(si) + comment_block)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        data = Path(loc["path"]).read_bytes()
        return _extract_vorbis_comment(data, "PICARD")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        p = Path(loc["path"])
        if p.exists():
            p.unlink()
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not _STORE.exists():
            return []
        refs = []
        for f in _STORE.glob(f"{manifest_id}_*.flac"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
