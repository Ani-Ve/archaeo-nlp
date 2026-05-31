#!/usr/bin/env python3
import os
import sys
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

if __name__ == "__main__":
    dev = os.environ.get("DEV", "1") == "1"
    uvicorn.run(
        "web.server:app",
        host=os.environ.get("HOST", "127.0.0.1" if dev else "0.0.0.0"),
        port=int(os.environ.get("PORT", "8000")),
        reload=dev,
        reload_dirs=[str(ROOT / "web"), str(ROOT / "src")] if dev else None,
    )
