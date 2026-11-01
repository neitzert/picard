"""Comet ML adapter -- stores chunks as experiment parameters.

Requires: comet_ml
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "comet-experiment"
_API_DOCS_URL  = "https://www.comet.com/docs/v2/api-and-sdk/rest-api/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CometExperimentAdapter(Adapter):

    def __init__(
        self,
        *,
        api_key: str = "",
        project_name: str = "picard-chunks",
        workspace: str = "",
    ) -> None:
        self._api_key = api_key
        self._project_name = project_name
        self._workspace = workspace
        self._reg: dict[str, tuple[str, str]] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "comet-ml", "type": "experiment-tracking"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)

        def _write():
            import comet_ml
            kwargs = dict(
                api_key=self._api_key or None,
                project_name=self._project_name,
                auto_param_logging=False,
                auto_metric_logging=False,
                log_code=False,
                log_env_details=False,
            )
            if self._workspace:
                kwargs["workspace"] = self._workspace
            exp = comet_ml.Experiment(**kwargs)
            exp.log_parameter(f"picard_{token}", encoded_chunk)
            exp.add_tag(f"picard-{manifest_id}")
            exp_key = exp.get_key()
            exp.end()
            return exp_key

        exp_key = await asyncio.to_thread(_write)
        self._reg[token] = (exp_key, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"exp_key": exp_key, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token][1]

        def _read():
            import comet_ml
            api = comet_ml.API(api_key=self._api_key or None)
            exp = api.get_experiment_by_key(loc["exp_key"])
            params = exp.get_parameters_summary()
            for p in params:
                if p.get("name") == f"picard_{token}":
                    return p.get("valueCurrent", "")
            return ""

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc.get("token", ""), None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            import comet_ml
            api = comet_ml.API(api_key=self._api_key or None)
            exps = api.get_experiments(
                workspace=self._workspace or None,
                project_name=self._project_name,
            )
            refs = []
            for exp in exps:
                tags = [t.get("name", "") for t in (exp.get_tags() or [])]
                if f"picard-{manifest_id}" not in tags:
                    continue
                params = exp.get_parameters_summary()
                for p in params:
                    name = p.get("name", "")
                    if name.startswith("picard_"):
                        token = name[len("picard_"):]
                        loc = json.dumps({"exp_key": exp.key, "token": token})
                        refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
                        break
            return refs

        return await asyncio.to_thread(_list)

    async def health_check(self) -> bool:
        try:
            import comet_ml  # noqa: F401
            return True
        except ImportError:
            return False
