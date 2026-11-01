import asyncio, os
import pytest
from picard.adapters.php_phpdoc_adapter import PhpPhpdocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PHP_PHPDOC_TOKEN"),
    reason="PHP_PHPDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PHP_PHPDOC_TOKEN"), reason="PHP_PHPDOC_TOKEN not set")


def test_php_phpdoc_round_trip():
    async def _run():
        a = PhpPhpdocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "php-phpdoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PHP_PHPDOC_TOKEN"), reason="PHP_PHPDOC_TOKEN not set")


def test_php_phpdoc_health():
    async def _run():
        a = PhpPhpdocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
