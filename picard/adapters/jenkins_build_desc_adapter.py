"""Jenkins adapter -- stores chunks in build descriptions.

Triggers a parameterized build and sets its description to the encoded chunk.

Requires: httpx
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "jenkins-build-desc"
_API_DOCS_URL  = "https://www.jenkins.io/doc/book/using/remote-access-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cae39f9f375b8e8d"
_AUTH_TYPE     = "basic"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class JenkinsBuildDescAdapter(Adapter):

    def __init__(
        self,
        *,
        jenkins_url: str = "",
        username: str = "",
        api_token: str = "",
        job_name: str = "picard-store",
    ) -> None:
        self._jenkins_url = jenkins_url.rstrip("/")
        self._username = username
        self._api_token = api_token
        self._job_name = job_name
        self._reg: dict[str, str] = {}

    def _auth(self):
        return (self._username, self._api_token) if self._username else None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "jenkins", "type": "ci-cd"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        import httpx
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)

        # Queue a build with token as parameter
        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.post(
                f"{self._jenkins_url}/job/{self._job_name}/buildWithParameters",
                params={"PICARD_TOKEN": token, "PICARD_MANIFEST": manifest_id},
                timeout=10,
            )
            r.raise_for_status()
            # Get the queue item location
            queue_url = r.headers.get("Location", "")

        # Poll for the build number
        import time
        build_number = None
        for _ in range(20):
            await asyncio.sleep(1)
            try:
                async with httpx.AsyncClient(auth=self._auth()) as client:
                    r = await client.get(f"{queue_url}api/json", timeout=5)
                    data = r.json()
                    if "executable" in data:
                        build_number = data["executable"]["number"]
                        break
            except Exception:
                continue

        if build_number is None:
            raise RuntimeError("build did not start within timeout")

        # Set description
        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.post(
                f"{self._jenkins_url}/job/{self._job_name}/{build_number}/submitDescription",
                data={"description": encoded_chunk},
                timeout=10,
            )
            r.raise_for_status()

        self._reg[token] = encoded_chunk
        loc = json.dumps({"job": self._job_name, "build": build_number, "token": token})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import httpx
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]

        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.get(
                f"{self._jenkins_url}/job/{loc['job']}/{loc['build']}/api/json",
                params={"tree": "description"},
                timeout=10,
            )
            r.raise_for_status()
            return r.json().get("description", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import httpx
        loc = json.loads(ref.location)
        self._reg.pop(loc.get("token", ""), None)
        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.post(
                f"{self._jenkins_url}/job/{loc['job']}/{loc['build']}/submitDescription",
                data={"description": ""},
                timeout=10,
            )
            r.raise_for_status()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import httpx
        refs = []
        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.get(
                f"{self._jenkins_url}/job/{self._job_name}/api/json",
                params={"tree": "builds[number,description,actions[parameters[name,value]]]"},
                timeout=10,
            )
            r.raise_for_status()
            for build in r.json().get("builds", []):
                # Find PICARD_MANIFEST parameter
                for action in build.get("actions", []):
                    for param in action.get("parameters", []):
                        if param.get("name") == "PICARD_MANIFEST" and param.get("value") == manifest_id:
                            # Find token
                            for p2 in action.get("parameters", []):
                                if p2.get("name") == "PICARD_TOKEN":
                                    token = p2.get("value", "")
                                    loc = json.dumps({
                                        "job": self._job_name,
                                        "build": build["number"],
                                        "token": token,
                                    })
                                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
        return refs

    async def health_check(self) -> bool:
        try:
            import httpx
            async with httpx.AsyncClient(auth=self._auth()) as client:
                r = await client.get(f"{self._jenkins_url}/api/json", timeout=5)
                return r.status_code < 500
        except Exception:
            return False
