"""Load *this* service's ``app`` package under a private name.

Every service in the workspace ships a top-level ``app`` package, so all
three collide in a single pytest process. Instead of fighting over that
namespace (evicting cached modules, shuffling ``sys.path``), this conftest
loads the gateway package directly from its own directory under a private
alias (``_gateway_app``). The shared ``app`` namespace is left untouched, so
the other services' tests keep resolving to their own packages regardless
of collection order. (Same pattern as ``server/todos/tests/conftest.py``.)
"""

import importlib
import importlib.util
import sys
from pathlib import Path

_PKG = "_gateway_app"
if _PKG not in sys.modules:
    service_root = Path(__file__).resolve().parents[1]
    pkg_dir = service_root / "app"
    spec = importlib.util.spec_from_file_location(
        _PKG, pkg_dir / "__init__.py", submodule_search_locations=[str(pkg_dir)]
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[_PKG] = module
    spec.loader.exec_module(module)

import pytest


@pytest.fixture(scope="session")
def schema():
    """The gateway GraphQL schema (bound to this service's package)."""
    return importlib.import_module(f"{_PKG}.schema").SCHEMA
