"""
PosixMqueueAdapter -- stores PICARD chunks in POSIX message queues.

Queues appear in /dev/mqueue/ as virtual files and persist until mq_unlink or
reboot. Uses ctypes to call librt mq_open/mq_send/mq_receive/mq_unlink.

Source: https://man7.org/linux/man-pages/man7/mq_overview.7.html
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("posix_mqueue_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "posix-mqueue"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://man7.org/linux/man-pages/man7/mq_overview.7.html"
_API_VERSION   = "linux-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:1718a1b2b9be9845"
_AUTH_TYPE     = "none"

_O_CREAT  = 0o100
_O_RDWR   = 2
_MQ_OPEN_MAX_MSG  = 10
_MQ_OPEN_MSG_SIZE = 65600

try:
    _librt = ctypes.CDLL("librt.so.1", use_errno=True)
    _mq_open    = _librt.mq_open
    _mq_send    = _librt.mq_send
    _mq_receive = _librt.mq_receive
    _mq_close   = _librt.mq_close
    _mq_unlink  = _librt.mq_unlink
    _mq_open.restype    = ctypes.c_int
    _mq_send.restype    = ctypes.c_int
    _mq_receive.restype = ctypes.c_ssize_t
    _mq_close.restype   = ctypes.c_int
    _mq_unlink.restype  = ctypes.c_int
    _LIBRT_OK = True
except Exception:
    _LIBRT_OK = False

class _MqAttr(ctypes.Structure):
    _fields_ = [
        ("mq_flags",   ctypes.c_long),
        ("mq_maxmsg",  ctypes.c_long),
        ("mq_msgsize", ctypes.c_long),
        ("mq_curmsgs", ctypes.c_long),
    ]

_index: dict[str, str] = {}


@register_adapter
class PosixMqueueAdapter(Adapter):
    """Stores PICARD chunks in POSIX message queues via /dev/mqueue."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "posix-mqueue"},
        )

    def _qname(self, token: str) -> bytes:
        return f"/picard.{token}".encode()

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not _LIBRT_OK:
            raise RuntimeError("librt not available on this system")
        token = uuid.uuid4().hex
        qname = self._qname(token)
        attr = _MqAttr(0, _MQ_OPEN_MAX_MSG, _MQ_OPEN_MSG_SIZE, 0)
        mqd = _mq_open(qname, _O_CREAT | _O_RDWR, 0o600, ctypes.byref(attr))
        if mqd < 0:
            raise OSError(ctypes.get_errno(), f"mq_open failed for {qname}")
        data = encoded_chunk.encode()
        ret = _mq_send(mqd, data, len(data), 0)
        _mq_close(mqd)
        if ret < 0:
            _mq_unlink(qname)
            raise OSError(ctypes.get_errno(), "mq_send failed")
        _index[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if not _LIBRT_OK:
            return ""
        token = json.loads(ref.location)["token"]
        qname = self._qname(token)
        mqd = _mq_open(qname, _O_RDWR, 0o600, None)
        if mqd < 0:
            return _index.get(token, "")
        buf = ctypes.create_string_buffer(_MQ_OPEN_MSG_SIZE)
        n = _mq_receive(mqd, buf, _MQ_OPEN_MSG_SIZE, None)
        if n > 0:
            data = buf.raw[:n]
            _mq_send(mqd, data, n, 0)
            _mq_close(mqd)
            return data.decode(errors="replace")
        _mq_close(mqd)
        return _index.get(token, "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if not _LIBRT_OK:
            return False
        token = json.loads(ref.location)["token"]
        qname = self._qname(token)
        _index.pop(token, None)
        return _mq_unlink(qname) == 0

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        mq_dir = "/dev/mqueue"
        try:
            entries = os.listdir(mq_dir)
        except OSError:
            entries = []
        for name in entries:
            if not name.startswith("picard."):
                continue
            token = name[len("picard."):]
            chunk = _index.get(token, "")
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        return os.path.ismount("/dev/mqueue") if os.path.exists("/dev/mqueue") else False

    async def close(self) -> None:
        pass
