"""Start Whiteshark Save Manager server and open browser."""
from __future__ import annotations

import argparse
import threading
import time
import webbrowser

import uvicorn

from .config import load_config
from .paths import app_root


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Whiteshark Save Manager")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--browser", action="store_true", help="Do not use — refresh the existing 8787 tab")
    args = parser.parse_args(argv)

    cfg = load_config()
    host = args.host or cfg.get("api", {}).get("host") or "127.0.0.1"
    port = int(args.port or cfg.get("api", {}).get("port") or 8787)

    url = f"http://{host}:{port}/"
    print(f"Whiteshark Save Manager")
    print(f"  root: {app_root()}")
    print(f"  ui:   {url}  — refresh that tab, no new tab")
    print(f"  Close Save Garage / AstraXo / Shuttle while pairing (ports 1004-1006).")

    if args.browser:
        def _open():
            time.sleep(0.8)
            webbrowser.open(url)

        threading.Thread(target=_open, daemon=True).start()

    uvicorn.run(
        "backend.app:app",
        host=host,
        port=port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()