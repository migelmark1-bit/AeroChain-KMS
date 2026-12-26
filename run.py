"""One-command launcher for AeroChain KMS (Airport Licensing Blockchain KMS)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn


def main() -> None:
    host = os.environ.get("KMS_HOST", "127.0.0.1")
    port = int(os.environ.get("KMS_PORT", "8080"))
    print(f"\n  AeroChain KMS — Airport Licensing Blockchain Knowledge Management System")
    print(f"  Open in browser: http://{host}:{port}\n")
    uvicorn.run("backend.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
