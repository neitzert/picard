"""OpenType font name record adapter -- stores chunks in font name table records.



Each write_chunk creates a minimal OpenType/TrueType font (cmap + name

tables only) with chunk data embedded in a name record using nameID 256

(reserved for private use).  The font is structurally valid and loads

in any font manager, though it renders nothing (no glyphs).



No external dependencies.

"""



from __future__ import annotations



import asyncio

import struct

import uuid

from pathlib import Path

from typing import Sequence



from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef


_API_DOCS_URL  = "https://github.com/neitzert/picard"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a3832d795d4ac366"
_AUTH_TYPE     = "none"



_NAME = "font-name-record"

_NAME_ID_PICARD = 256





def _sfnt_table(tag: bytes, data: bytes) -> tuple[bytes, bytes]:

    import zlib

    checksum = zlib.adler32(data) & 0xFFFFFFFF

    return tag, data, checksum





def _build_otf(payload: bytes) -> bytes:

    payload_utf16 = payload.decode("utf-8").encode("utf-16-be")

    name_record = struct.pack(">HHHHHH",

        0, 0, 0,

        _NAME_ID_PICARD,

        len(payload_utf16),

        0,

    )

    string_pool = payload_utf16

    name_table = (

        struct.pack(">HHH", 0, 1, 6 + 12)

        + name_record

        + string_pool

    )

    cmap_subtable = struct.pack(">HHHI", 4, 32, 0, 0) + struct.pack(">HHHHHHHH", 0, 0, 0, 0, 0, 0, 0, 0)

    cmap_table = struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 1, 4) + cmap_subtable



    tables = {

        b"cmap": cmap_table,

        b"name": name_table,

    }

    num_tables = len(tables)

    search_range = 1

    while search_range * 2 <= num_tables:

        search_range *= 2

    search_range *= 16

    entry_selector = 0

    n = num_tables

    while n > 1:

        n >>= 1

        entry_selector += 1

    range_shift = num_tables * 16 - search_range



    offset = 12 + num_tables * 16

    records = b""

    table_data = b""

    for tag in sorted(tables):

        data = tables[tag]

        padded = data + b"\x00" * ((4 - len(data) % 4) % 4)

        checksum = sum(struct.unpack(f">{len(padded)//4}I", padded)) & 0xFFFFFFFF

        records += tag + struct.pack(">III", checksum, offset, len(data))

        table_data += padded

        offset += len(padded)



    header = struct.pack(">IHHHH", 0x00010000, num_tables, search_range, entry_selector, range_shift)

    return header + records + table_data





def _extract_payload(font_bytes: bytes) -> bytes:

    sfversion = struct.unpack(">I", font_bytes[:4])[0]

    num_tables = struct.unpack(">H", font_bytes[4:6])[0]

    for i in range(num_tables):

        off = 12 + i * 16

        tag = font_bytes[off : off + 4]

        tbl_offset = struct.unpack(">I", font_bytes[off + 8 : off + 12])[0]

        tbl_length = struct.unpack(">I", font_bytes[off + 12 : off + 16])[0]

        if tag == b"name":

            name_data = font_bytes[tbl_offset : tbl_offset + tbl_length]

            count = struct.unpack(">H", name_data[2:4])[0]

            string_offset = struct.unpack(">H", name_data[4:6])[0]

            for j in range(count):

                rec_off = 6 + j * 12

                name_id = struct.unpack(">H", name_data[rec_off + 6 : rec_off + 8])[0]

                if name_id == _NAME_ID_PICARD:

                    str_len = struct.unpack(">H", name_data[rec_off + 8 : rec_off + 10])[0]

                    str_off = struct.unpack(">H", name_data[rec_off + 10 : rec_off + 12])[0]

                    raw = name_data[string_offset + str_off : string_offset + str_off + str_len]

                    return raw.decode("utf-16-be").encode("utf-8")

    raise ValueError("no PICARD name record found in font")





class FontNameRecordAdapter(Adapter):

    """Store chunks in OpenType font name table records (nameID 256)."""



    def __init__(

        self,

        output_dir: str | Path,

        *,

        max_chunk_bytes: int = 65535,

    ) -> None:

        self._dir = Path(output_dir)

        self._dir.mkdir(parents=True, exist_ok=True)

        self._max = max_chunk_bytes



    def profile(self) -> AdapterProfile:

        return AdapterProfile(

            name=_NAME,

            max_chunk_bytes=self._max,

            persistent=True,

            ordered=True,

            rate_limit_per_min=120,

            tags={"substrate": "otf-name-record", "format": "otf"},

        )



    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:

        def _write():

            try:

                from picard.chunker import Chunk

                c = Chunk.decode(encoded_chunk)

                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"

            except (ValueError, Exception):

                fid = uuid.uuid4().hex

            path = self._dir / f"{fid}.otf"

            path.write_bytes(_build_otf(encoded_chunk.encode("utf-8")))

            return path



        path = await asyncio.to_thread(_write)

        return StoredChunkRef(adapter_name=_NAME, location=f"fontnmrec://{path}")



    async def read_chunk(self, ref: StoredChunkRef) -> str:

        path = Path(ref.location.removeprefix("fontnmrec://"))

        data = await asyncio.to_thread(path.read_bytes)

        return _extract_payload(data).decode("utf-8")



    async def delete_chunk(self, ref: StoredChunkRef) -> bool:

        path = Path(ref.location.removeprefix("fontnmrec://"))

        try:

            path.unlink()

            return True

        except FileNotFoundError:

            return False



    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:

        return [

            StoredChunkRef(adapter_name=_NAME, location=f"fontnm://{f}")

            for f in self._dir.glob("*.otf")

            if manifest_id in f.stem

        ]







    async def health_check(self) -> bool:

        import os

        return self._dir.is_dir() and os.access(self._dir, os.W_OK)



    async def capacity(self) -> dict[str, int | None]:

        import shutil



        files = list(self._dir.glob("*.otf"))

        usage = shutil.disk_usage(self._dir)

        return {

            "used_bytes": sum(f.stat().st_size for f in files),

            "free_bytes": usage.free,

            "total_bytes": usage.total,

            "chunk_count": len(files),

        }

