"""Make ``app`` imports resolve to *this* service's package.

All three services ship a top-level ``app`` package. When the whole workspace
is tested in one pytest process, a previously imported ``app`` would shadow
this service's package, so drop any cached ``app`` modules and put this
service's root first on the import path.
"""

import sys
from pathlib import Path

for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
    del sys.modules[name]

service_root = str(Path(__file__).resolve().parents[1])
if service_root not in sys.path:
    sys.path.insert(0, service_root)