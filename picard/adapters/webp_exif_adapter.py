"""WebP EXIF metadata adapter -- stores chunks in WebP image EXIF data.

Embeds chunk in the UserComment EXIF tag of a minimal WebP image.
Uses Pillow for image creation and piexif for EXIF manipulation.
Carrier files: ~/.picard/stego/webp-exif/.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "webp-exif"
_STORE = Path.home() / ".picard" / "stego" / "webp-exif"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class WebpExifAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"requires": "Pillow,piexif", "substrate": "webp-exif-usercomment"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import piexif
        from PIL import Image
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.webp"
        img = Image.new("RGB", (1, 1), color=(0, 0, 0))
        # EXIF UserComment: ASCII encoding prefix + text
        user_comment = b"ASCII\x00\x00\x00" + encoded_chunk.encode("ascii", errors="replace")
        exif_dict = {
            "Exif": {piexif.ExifIFD.UserComment: user_comment},
            "0th": {piexif.ImageIFD.ImageDescription: manifest_id.encode("ascii")},
        }
        exif_bytes = piexif.dump(exif_dict)
        img.save(str(path), "webp", exif=exif_bytes)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import piexif
        from PIL import Image
        loc = json.loads(ref.location)
        img = Image.open(loc["path"])
        exif_data = img.info.get("exif", b"")
        exif_dict = piexif.load(exif_data)
        user_comment = exif_dict.get("Exif", {}).get(piexif.ExifIFD.UserComment, b"")
        # Strip ASCII prefix
        if user_comment.startswith(b"ASCII\x00\x00\x00"):
            return user_comment[8:].decode("ascii")
        return user_comment.decode("utf-8", errors="replace")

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
        for f in _STORE.glob(f"{manifest_id}_*.webp"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            import piexif
            from PIL import Image
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except ImportError:
            return False
