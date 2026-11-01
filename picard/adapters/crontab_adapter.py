"""Crontab adapter — stores chunks in crontab comment fields.



Each chunk becomes a crontab entry with the data in a comment:

  # PICARD:<chunk_id>:<encoded_data>

  * * * * * /bin/true



The job itself is a harmless no-op; the payload rides in the comment.



Requires: crontab command-line tool

"""



from __future__ import annotations



import asyncio

import uuid

from typing import Sequence



from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

from picard.chunker import Chunk


_API_DOCS_URL  = "https://pubs.opengroup.org/onlinepubs/9699919799/utilities/crontab.html"
_API_VERSION   = "posix"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:fa478c5a49ea38d3"
_AUTH_TYPE     = "none"





class CrontabAdapter(Adapter):

    """Scatter chunks into crontab entries as comments."""



    def __init__(

        self,

        *,

        user: str | None = None,

        max_chunk_bytes: int = 4096,

    ) -> None:

        self._user = user

        self._max = max_chunk_bytes

        self._cache: dict[str, str] = {}



    def profile(self) -> AdapterProfile:

        return AdapterProfile(

            name="crontab",

            max_chunk_bytes=self._max,

            persistent=True,

            ordered=False,

            rate_limit_per_min=30,

        )



    async def _run_crontab(self, *args: str, stdin: str | None = None) -> str:

        """Run a crontab command and return stdout.



        Abstracted for easy mocking in tests.

        """

        cmd = ["crontab"]

        if self._user:

            cmd.extend(["-u", self._user])

        cmd.extend(args)



        proc = await asyncio.create_subprocess_exec(

            *cmd,

            stdin=asyncio.subprocess.PIPE if stdin else None,

            stdout=asyncio.subprocess.PIPE,

            stderr=asyncio.subprocess.PIPE,

        )

        stdout, stderr = await proc.communicate(

            input=stdin.encode() if stdin else None,

        )

        if proc.returncode != 0:

            raise RuntimeError(

                f"crontab failed: {stderr.decode().strip()}"

            )

        return stdout.decode().strip()



    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:

        chunk_id = uuid.uuid4().hex[:12]

        user_label = self._user or "current"



        # Build the crontab entry — data rides in the comment, no executable job

        entry = f"# PICARD:{chunk_id}:{encoded_chunk}"



        # Try to append to existing crontab

        try:

            existing = await self._run_crontab("-l")

        except Exception:

            existing = ""



        new_crontab = f"{existing}\n{entry}\n" if existing else f"{entry}\n"



        try:

            await self._run_crontab("-", stdin=new_crontab)

        except Exception as exc:

            import warnings

            warnings.warn(

                f"crontab install failed: {exc}; chunk cached in-process only (not persistent)",

                RuntimeWarning,

                stacklevel=2,

            )



        location = f"crontab://{user_label}/{chunk_id}"

        self._cache[location] = encoded_chunk

        return StoredChunkRef(adapter_name="crontab", location=location)



    async def read_chunk(self, ref: StoredChunkRef) -> str:

        if ref.location in self._cache:

            return self._cache[ref.location]



        # Extract chunk_id from location

        chunk_id = ref.location.rsplit("/", 1)[-1]

        marker = f"PICARD:{chunk_id}:"



        try:

            output = await self._run_crontab("-l")

            for line in output.splitlines():

                if line.startswith("# ") and marker in line:

                    # Format: # PICARD:<chunk_id>:<data>

                    _, rest = line.split(marker, 1)

                    return rest

        except Exception:

            pass



        raise KeyError(f"chunk not found: {ref.location}")



    async def delete_chunk(self, ref: StoredChunkRef) -> bool:

        existed = ref.location in self._cache

        self._cache.pop(ref.location, None)



        # Try to remove from live crontab

        chunk_id = ref.location.rsplit("/", 1)[-1]

        marker = f"PICARD:{chunk_id}:"



        try:

            output = await self._run_crontab("-l")

            lines = output.splitlines()

            filtered: list[str] = []

            i = 0

            while i < len(lines):

                line = lines[i]

                if line.startswith("# ") and marker in line:

                    i += 1

                    # skip legacy /bin/true job line if present

                    if i < len(lines) and lines[i].strip() == "* * * * * /bin/true":

                        i += 1

                    continue

                filtered.append(line)

                i += 1

            new_crontab = "\n".join(filtered) + "\n"

            await self._run_crontab("-", stdin=new_crontab)

        except Exception:

            pass



        return existed



    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:

        refs: list[StoredChunkRef] = []

        for loc, data in self._cache.items():

            try:

                chunk = Chunk.decode(data)

                if chunk.manifest_id == manifest_id:

                    refs.append(StoredChunkRef(adapter_name="crontab", location=loc))

            except Exception:

                continue

        return refs



    async def health_check(self) -> bool:

        import shutil



        return shutil.which("crontab") is not None



    async def capacity(self) -> dict[str, int | None]:

        used = sum(len(v.encode()) for v in self._cache.values())

        return {

            "used_bytes": used,

            "free_bytes": None,

            "total_bytes": None,

            "chunk_count": len(self._cache),

        }

