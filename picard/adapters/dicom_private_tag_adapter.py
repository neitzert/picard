"""DICOM private tag adapter -- stores chunks in DICOM private tag (0009,1010).

Uses pydicom if available; falls back to raw DICOM Part 10 byte construction.
"""
from __future__ import annotations

import json
import os
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "dicom-private-tag"
_API_DOCS_URL  = "https://dicom.nema.org/medical/dicom/current/output/chtml/part18/PS3.18.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:394d044c3e7a7d15"
_AUTH_TYPE     = "none"
_PRIVATE_CREATOR = "PICARD"
_GROUP = 0x0009
_ELEM_CREATOR = 0x0010
_ELEM_DATA = 0x1010


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _pack_element(group: int, elem: int, vr: str, value: bytes) -> bytes:
    tag = struct.pack("<HH", group, elem)
    vr_bytes = vr.encode("ascii")
    val_len = len(value)
    if vr in ("OB", "OW", "SQ", "UC", "UR", "UT", "UN"):
        return tag + vr_bytes + b"\x00\x00" + struct.pack("<I", val_len) + value
    else:
        if val_len % 2 != 0:
            value += b" "
            val_len += 1
        return tag + vr_bytes + struct.pack("<H", val_len) + value


def _write_dicom(path: Path, encoded_chunk: str) -> None:
    try:
        import pydicom
        from pydicom.dataset import Dataset, FileDataset
        from pydicom.uid import ExplicitVRLittleEndian
        ds = Dataset()
        ds.file_meta = pydicom.Dataset()
        ds.file_meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.2"
        ds.file_meta.MediaStorageSOPInstanceUID = pydicom.uid.generate_uid()
        ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        ds.is_little_endian = True
        ds.is_implicit_VR = False
        ds.add_new((0x0009, 0x0010), "LO", _PRIVATE_CREATOR)
        ds.add_new((0x0009, 0x1010), "LT", encoded_chunk)
        pydicom.dcmwrite(str(path), ds)
        return
    except ImportError:
        pass
    # Raw fallback: DICOM Part 10 preamble + magic + elements
    preamble = b"\x00" * 128 + b"DICM"
    creator_val = _PRIVATE_CREATOR.encode("ascii")
    if len(creator_val) % 2:
        creator_val += b" "
    data_val = encoded_chunk.encode("utf-8")
    if len(data_val) % 2:
        data_val += b" "
    elements = (
        _pack_element(_GROUP, _ELEM_CREATOR, "LO", creator_val) +
        _pack_element(_GROUP, _ELEM_DATA, "LT", data_val)
    )
    path.write_bytes(preamble + elements)


def _read_dicom(path: Path) -> str:
    try:
        import pydicom
        ds = pydicom.dcmread(str(path))
        return str(ds[(0x0009, 0x1010)].value)
    except ImportError:
        pass
    data = path.read_bytes()
    if data[:4] != b"\x00" * 4 or b"DICM" not in data[128:132]:
        raise ValueError("Not a valid DICOM file")
    marker = _PRIVATE_CREATOR.encode("ascii")
    idx = data.find(b"\x09\x00\x10\x10")
    if idx < 0:
        raise ValueError("Private tag (0009,1010) not found")
    # Skip tag (4) + VR (2) + length (2 or 4)
    offset = idx + 4
    vr = data[offset:offset + 2]
    if vr in (b"OB", b"OW", b"SQ", b"UC", b"UR", b"UT", b"UN"):
        length = struct.unpack("<I", data[offset + 4:offset + 8])[0]
        val = data[offset + 8:offset + 8 + length]
    else:
        length = struct.unpack("<H", data[offset + 2:offset + 4])[0]
        val = data[offset + 4:offset + 4 + length]
    return val.decode("utf-8").rstrip()


class DicomPrivateTagAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/dicom-private-tag"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_536,
            persistent=True,
            ordered=False,
            tags={"substrate": "dicom-private-tag", "format": "dicom"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.dcm"
        _write_dicom(path, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return _read_dicom(Path(json.loads(ref.location)["path"]))

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(json.loads(ref.location)["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for f in self._dir.glob("*.dcm"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
