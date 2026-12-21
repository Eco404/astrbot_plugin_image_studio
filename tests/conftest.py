from __future__ import annotations

import sys
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

# Keep the host selected by verify.py --astrbot-root ahead of the sibling checkout.
host_source = str(WORKSPACE_ROOT / "AstrBot")
if host_source not in sys.path:
    sys.path.append(host_source)
