"""MLflow tracking adapter -- stores chunks as run parameters.

Uses a local or remote MLflow tracking server. No credentials needed
for a local file-based store (the default).

Requires: mlflow
"""
from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "mlflow-param"
_API_DOCS_URL  = "https://mlflow.org/docs/latest/rest-api.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:b7c287697af643bb"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class MlflowParamAdapter(Adapter):

    def __init__(
        self,
        *,
        tracking_uri: str = "",
        experiment_name: str = "picard-chunks",
    ) -> None:
        self._tracking_uri = tracking_uri
        self._experiment_name = experiment_name
        self._reg: dict[str, tuple[str, str]] = {}  # token -> (run_id, encoded_chunk)

    def _client(self):
        import mlflow
        if self._tracking_uri:
            mlflow.set_tracking_uri(self._tracking_uri)
        from mlflow.tracking import MlflowClient
        return MlflowClient()

    def _ensure_experiment(self) -> str:
        import mlflow
        if self._tracking_uri:
            mlflow.set_tracking_uri(self._tracking_uri)
        exp = mlflow.get_experiment_by_name(self._experiment_name)
        if exp is None:
            return mlflow.create_experiment(self._experiment_name)
        return exp.experiment_id

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "mlflow", "type": "experiment-tracking"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        import uuid
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)

        def _write():
            import mlflow
            if self._tracking_uri:
                mlflow.set_tracking_uri(self._tracking_uri)
            exp_id = self._ensure_experiment()
            client = self._client()
            run = client.create_run(experiment_id=exp_id)
            run_id = run.info.run_id
            client.log_param(run_id, f"picard_{token}", encoded_chunk)
            client.set_tag(run_id, "picard_manifest", manifest_id)
            client.set_tag(run_id, "picard_token", token)
            return run_id

        run_id = await asyncio.to_thread(_write)
        self._reg[token] = (run_id, encoded_chunk)
        location = json.dumps({"run_id": run_id, "token": token})
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token][1]

        def _read():
            client = self._client()
            run = client.get_run(loc["run_id"])
            return run.data.params.get(f"picard_{token}", "")

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        run_id = loc["run_id"]

        def _delete():
            client = self._client()
            client.set_tag(run_id, f"picard_deleted_{token}", "1")

        await asyncio.to_thread(_delete)
        self._reg.pop(token, None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            import mlflow
            if self._tracking_uri:
                mlflow.set_tracking_uri(self._tracking_uri)
            runs = mlflow.search_runs(
                experiment_names=[self._experiment_name],
                filter_string=f"tags.picard_manifest = '{manifest_id}'",
                output_format="list",
            )
            refs = []
            for run in runs:
                token = run.data.tags.get("picard_token", "")
                if not token:
                    continue
                deleted_key = f"picard_deleted_{token}"
                if deleted_key in run.data.tags:
                    continue
                loc = json.dumps({"run_id": run.info.run_id, "token": token})
                refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            return refs

        return await asyncio.to_thread(_list)

    async def health_check(self) -> bool:
        try:
            import asyncio

            def _check():
                from mlflow.tracking import MlflowClient
                if self._tracking_uri:
                    import mlflow
                    mlflow.set_tracking_uri(self._tracking_uri)
                MlflowClient().search_experiments(max_results=1)

            await asyncio.to_thread(_check)
            return True
        except Exception:
            return False
