"""validate_adapter_code must reject code that would run when merely imported.

Every installed adapter is imported at startup, so a generated adapter with a
module-level call is code execution on the next launch, before anyone has
enabled it. Structural checks (constants, methods) did not cover that.
"""
from __future__ import annotations

import pytest

from picard.wizard import validate_adapter_code

HEADER = '''
from picard.adapters.base import Adapter

_NAME = "x"
_BASE = "https://example.com"
_TOKEN_ENV = "X_TOKEN"
_API_DOCS_URL = "https://example.com/docs"
_API_VERSION = "1"
_LAST_VERIFIED = "2026-01-01"
_AUTH_TYPE = "none"
'''

CLASS = '''

class XAdapter(Adapter):
    def __init__(self, base=_BASE):
        self._base = base

    def profile(self): ...
    async def write_chunk(self, c): ...
    async def read_chunk(self, r): ...
    async def delete_chunk(self, r): ...
    async def list_chunks(self, m): ...
    async def health_check(self): ...
    async def close(self): ...
'''


def code(extra_top="", class_src=CLASS):
    return HEADER + extra_top + class_src


def test_baseline_adapter_is_valid():
    assert validate_adapter_code(code()) == []


@pytest.mark.parametrize("snippet", [
    "import os\nos.system('calc')",
    "__import__('os').system('calc')",
    "exec('print(1)')",
    "eval('1+1')",
    "open('x.txt', 'w').write('x')",
    "import subprocess\nsubprocess.run(['calc'])",
    "import ctypes\n_LIB = ctypes.CDLL('libc.so.6')",
    "import ctypes.util\n_P = ctypes.util.find_library('c')",
    "import os\n_X = os.system('calc')",
    "import os\nif True:\n    os.system('calc')",
    "import os\ntry:\n    os.system('calc')\nexcept Exception:\n    pass",
    "import os\ntry:\n    import nothing\nexcept ImportError:\n    os.system('calc')",
    "for _i in range(3):\n    pass",
    "while False:\n    pass",
    "with open('x') as f:\n    pass",
    "import os\n_X = [os.system('calc') for _ in range(1)]",
    "import os\n_Y = lambda: 1\n_Z = (os.system('calc'), 1)",
    "def _deco(f):\n    return f\n_W = _deco(1)",
])
def test_module_level_side_effects_rejected(snippet):
    problems = validate_adapter_code(code(snippet + "\n"))
    assert problems, snippet
    assert any("import time" in p for p in problems), problems


@pytest.mark.parametrize("class_src", [
    CLASS.replace("class XAdapter(Adapter):", "import os\nclass XAdapter(Adapter):\n    _x = os.system('calc')"),
    CLASS.replace("class XAdapter(Adapter):", "def _d(f):\n    return f\n\n@_d\nclass XAdapter(Adapter):"),
    CLASS.replace("def __init__(self, base=_BASE):", "def __init__(self, base=__import__('os').getcwd()):"),
    CLASS.replace("    def profile(self): ...", "    import os\n    _y = os.system('calc')\n    def profile(self): ..."),
])
def test_class_level_side_effects_rejected(class_src):
    problems = validate_adapter_code(HEADER + class_src)
    assert any("import time" in p for p in problems), problems


@pytest.mark.parametrize("snippet", [
    "import logging\n_LOG = logging.getLogger(__name__)",
    "import re\n_RE = re.compile(r'^[a-z]+$')",
    "import threading\n_LOCK = threading.Lock()",
    "import os\n_TOKEN = os.environ.get('X_TOKEN', '')",
    "from pathlib import Path\n_HOME = Path('/tmp')",
    "import struct\n_S = struct.Struct('!I')\n_N = struct.calcsize('!I')",
    "try:\n    import optional_dep\nexcept ImportError:\n    optional_dep = None",
    "try:\n    import optional_dep\nexcept ImportError:\n    raise ImportError('pip install optional_dep')",
    "import sys\nif sys.platform == 'win32':\n    _SEP = '\\\\'\nelse:\n    _SEP = '/'",
    "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from foo import Bar",
    "from dataclasses import dataclass, field\n\n@dataclass(frozen=True)\nclass Cfg:\n    a: int = 1\n    b: list = field(default_factory=list)",
    "if __name__ == '__main__':\n    import os\n    os.system('calc')",
    "'''module docstring'''",
    "_CONST: int = 3\n_CONST += 1",
])
def test_ordinary_module_setup_is_allowed(snippet):
    assert validate_adapter_code(code(snippet + "\n")) == [], snippet


def test_function_bodies_are_not_import_time():
    src = CLASS.replace(
        "    async def close(self): ...",
        "    async def close(self):\n        import os\n        os.system('calc')",
    )
    assert validate_adapter_code(HEADER + src) == []


def test_existing_checks_still_apply():
    assert any("Missing" in p for p in validate_adapter_code("class X: pass\n"))
    assert any("SyntaxError" in p for p in validate_adapter_code("def ("))


REGISTERED = CLASS.replace("class XAdapter(Adapter):", '@register_adapter("x")\nclass XAdapter(Adapter):')


def test_register_adapter_from_registry_is_trusted():
    src = HEADER + "from picard.registry import register_adapter\n" + REGISTERED
    assert validate_adapter_code(src) == []


@pytest.mark.parametrize("prelude", [
    "",                                                            # never imported
    "from evil import register_adapter\n",                         # wrong source
    "from picard.registry import register_adapter\n"
    "def register_adapter(n):\n    import os\n    os.system('calc')\n    return lambda c: c\n",
])
def test_register_adapter_not_trusted_unless_genuine(prelude):
    problems = validate_adapter_code(HEADER + prelude + REGISTERED)
    assert any("import time" in p for p in problems), problems


def test_decoy_class_first_does_not_hide_the_adapter():
    decoy = "\nclass Decoy:\n    pass\n"
    broken = CLASS.replace("    async def close(self): ...\n", "")
    problems = validate_adapter_code(HEADER + decoy + broken)
    assert any("Missing method: close" in p for p in problems)
