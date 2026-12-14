"""Compatibility runner shim so both `python main.py` and `uvicorn app.main:app` work."""

from __future__ import annotations

import uvicorn

from app.main import app  # noqa: F401
from app.settings import get_settings

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=get_settings().kbm_port, reload=False)
