"""Single-command local launcher for Digital Huang Binhong (exhibition + offline Q&A)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
DEFAULT_ENTRY = "http://127.0.0.1:8000"
DEFAULT_API = "http://127.0.0.1:8001"
NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def wait_for_http(url: str, proc: subprocess.Popen[bytes], timeout: float) -> tuple[bool, bytes]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False, b""
        try:
            with NO_PROXY_OPENER.open(url, timeout=2.0) as resp:
                if resp.status == 200:
                    return True, resp.read()
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.4)
    return False, b""


def main() -> int:
    parser = argparse.ArgumentParser(description="Start Digital Huang Binhong exhibition and offline Q&A service.")
    parser.add_argument("--entry-origin", default=DEFAULT_ENTRY, help="Public exhibition origin (default: http://127.0.0.1:8000)")
    parser.add_argument("--api-origin", default=DEFAULT_API, help="Internal Q&A API origin (default: http://127.0.0.1:8001)")
    parser.add_argument("--web-only", action="store_true", help="Start only the static exhibition server without offline Q&A")
    args = parser.parse_args()

    procs: list[subprocess.Popen[bytes]] = []
    try:
        step1 = "[1/1]" if args.web_only else "[1/2]"
        print(f"{step1} Starting exhibition server on {args.entry_origin} ...", flush=True)
        entry_proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "service.entry",
                "--entry-origin",
                args.entry_origin,
                "--api-origin",
                args.api_origin,
                "--root",
                str(ROOT),
            ],
            cwd=str(ROOT),
        )
        procs.append(entry_proc)
        ok_entry, _ = wait_for_http(f"{args.entry_origin}/", entry_proc, timeout=20.0)
        if not ok_entry:
            print("Error: exhibition server failed to bind.", file=sys.stderr, flush=True)
            return 1
        print(f"      Exhibition UI ready at {args.entry_origin}", flush=True)

        if not args.web_only:
            print(f"[2/2] Warming up offline retrieval API on {args.api_origin} ...", flush=True)
            api_proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "service.api",
                    "--entry-origin",
                    args.entry_origin,
                    "--api-origin",
                    args.api_origin,
                    "--root",
                    str(ROOT),
                ],
                cwd=str(ROOT),
            )
            procs.append(api_proc)
            ok_api, raw_health = wait_for_http(f"{args.api_origin}/api/health", api_proc, timeout=90.0)
            if ok_api:
                status = json.loads(raw_health.decode("utf-8")).get("status", "ok")
                print(f"      Offline retrieval index ready (status={status}).", flush=True)
            else:
                print("      Warning: offline Q&A API did not become ready in time; exhibition runs in local-browse fallback mode.", flush=True)

        print(f"\nDigital Huang Binhong is live at: {args.entry_origin}", flush=True)
        print("Press Ctrl+C to stop.\n", flush=True)
        return entry_proc.wait()
    except KeyboardInterrupt:
        print("\nStopping services ...", flush=True)
        return 0
    finally:
        for proc in reversed(procs):
            if proc.poll() is None:
                proc.terminate()
        for proc in reversed(procs):
            if proc.poll() is None:
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
