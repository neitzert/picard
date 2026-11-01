"""Windows WMI namespace adapter -- stores chunks as WMI class instances.

Creates instances of a custom WMI class in the root\\picard namespace.
Each instance has ChunkID (string key) and ChunkData (string payload) properties.

Windows only. Requires pywin32 or wmi package.

Requires: pywin32 (pip install pywin32) or wmi (pip install wmi)
"""
from __future__ import annotations

import json
import sys
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "windows-wmi"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/windows/win32/api/"
_API_VERSION   = "win32"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8a4de215ea6a031d"
_AUTH_TYPE     = "none"
_NAMESPACE = r"root\picard"
_CLASS = "PICARD_Chunk"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class WindowsWmiAdapter(Adapter):
    """Scatter chunks as WMI class instances in root\\picard namespace."""

    def __init__(self) -> None:
        self._conn = None

    def _get_conn(self):
        if self._conn is not None:
            return self._conn
        try:
            import wmi
            self._conn = wmi.WMI(namespace=_NAMESPACE)
        except Exception:
            import win32com.client
            self._conn = win32com.client.GetObject(f"winmgmts:{_NAMESPACE}")
        return self._conn

    def _ensure_class(self) -> None:
        try:
            import wmi
            c = wmi.WMI(namespace=r"root\picard")
            c.query(f"SELECT * FROM {_CLASS} WHERE ChunkID='__probe__'")
        except Exception:
            self._create_class()

    def _create_class(self) -> None:
        try:
            import win32com.client
            locator = win32com.client.Dispatch("WbemScripting.SWbemLocator")
            svc = locator.ConnectServer(".", r"root\picard")
        except Exception:
            import win32com.client
            locator = win32com.client.Dispatch("WbemScripting.SWbemLocator")
            try:
                svc = locator.ConnectServer(".", "root")
                ns = svc.Get("__Namespace").SpawnInstance_()
                ns.Name = "picard"
                ns.Put_()
                svc = locator.ConnectServer(".", r"root\picard")
            except Exception:
                return
        cls = svc.Get().SpawnInstance_()
        cls.Path_.Class = _CLASS
        prop1 = cls.Properties_.Add("ChunkID", 8)
        prop1.Qualifiers_.Add("Key", True)
        cls.Properties_.Add("ChunkData", 8)
        cls.Properties_.Add("ManifestID", 8)
        cls.Put_()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "pywin32 or wmi", "substrate": "windows-wmi", "platform": "windows"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if sys.platform != "win32":
            raise RuntimeError("Windows WMI adapter only works on Windows")
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        try:
            self._ensure_class()
            import wmi
            c = wmi.WMI(namespace=_NAMESPACE)
            c.query  # verify connection
            obj = c.new(_CLASS)
            obj.ChunkID = token
            obj.ChunkData = encoded_chunk
            obj.ManifestID = mid
            obj.put()
        except ImportError:
            import win32com.client
            locator = win32com.client.Dispatch("WbemScripting.SWbemLocator")
            svc = locator.ConnectServer(".", _NAMESPACE)
            obj = svc.Get(_CLASS).SpawnInstance_()
            obj.ChunkID = token
            obj.ChunkData = encoded_chunk
            obj.ManifestID = mid
            obj.Put_()
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"id": token, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        try:
            import wmi
            c = wmi.WMI(namespace=_NAMESPACE)
            rows = c.query(f"SELECT ChunkData FROM {_CLASS} WHERE ChunkID='{loc['id']}'")
            if not rows:
                raise KeyError(f"WMI chunk {loc['id']} not found")
            return rows[0].ChunkData
        except ImportError:
            import win32com.client
            locator = win32com.client.Dispatch("WbemScripting.SWbemLocator")
            svc = locator.ConnectServer(".", _NAMESPACE)
            rows = list(svc.ExecQuery(
                f"SELECT ChunkData FROM {_CLASS} WHERE ChunkID='{loc['id']}'"
            ))
            if not rows:
                raise KeyError(f"WMI chunk {loc['id']} not found")
            return rows[0].Properties_("ChunkData").Value

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            import wmi
            c = wmi.WMI(namespace=_NAMESPACE)
            rows = c.query(f"SELECT * FROM {_CLASS} WHERE ChunkID='{loc['id']}'")
            if rows:
                rows[0].delete()
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        try:
            import wmi
            c = wmi.WMI(namespace=_NAMESPACE)
            rows = c.query(f"SELECT ChunkID FROM {_CLASS} WHERE ManifestID='{manifest_id}'")
            return [
                StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"id": r.ChunkID, "manifest": manifest_id}),
                )
                for r in rows
            ]
        except Exception:
            return []

    async def health_check(self) -> bool:
        if sys.platform != "win32":
            return False
        try:
            import wmi
            wmi.WMI()
            return True
        except Exception:
            try:
                import win32com.client
                win32com.client.Dispatch("WbemScripting.SWbemLocator")
                return True
            except Exception:
                return False
