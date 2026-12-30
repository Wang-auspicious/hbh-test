"""Loopback entry point and shared HTTP boundary for both listeners."""
import argparse
import asyncio
import json
from pathlib import Path
import re

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
import httpx
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
ENTRY = "http://127.0.0.1:8000"
API = "http://127.0.0.1:8001"
HEALTH = ("GET", "/api/health")
ASK = ("POST", "/api/ask")
LIMIT = 65536


def port(origin):
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})", origin)
    if not match or int(match[1]) > 65535:
        raise ValueError("expected http://127.0.0.1:<port>")
    return int(match[1])


def route(request):
    return request.method, request.scope["raw_path"].decode("latin1")


async def validate_request(request, listener, entry_origin):
    headers = request.headers
    if headers.getlist("host") != [listener.removeprefix("http://")]:
        raise HTTPException(400, "Invalid Host")
    origins = headers.getlist("origin")
    if origins:
        if origins != [entry_origin]:
            raise HTTPException(403, "Invalid Origin")
    elif not (route(request) == HEALTH or
              (listener == entry_origin and request.method in ("GET", "HEAD")
               and not request.url.path.startswith("/api"))):
        raise HTTPException(403, "Missing Origin")

    lengths = headers.getlist("content-length")
    if lengths:
        if (len(lengths) != 1 or not re.fullmatch("[0-9]+", lengths[0])
                or "transfer-encoding" in headers):
            raise HTTPException(400, "Invalid framing")
        size = lengths[0].lstrip("0") or "0"
        if len(size) > 5 or int(size) > LIMIT:
            raise HTTPException(413)
    body = bytearray()
    async for part in request.stream():
        if len(body) + len(part) > LIMIT:
            raise HTTPException(413)
        body.extend(part)
    return bytes(body)


async def proxy_api(request, api_origin):
    method, path = route(request)
    if (method, path) not in (HEALTH, ASK) or request.scope["query_string"]:
        raise HTTPException(404)
    headers = {"Content-Type": "application/json"}
    if "origin" in request.headers:
        headers["Origin"] = request.headers["origin"]
    try:
        # No environment proxy, client-supplied Host, forwarding headers or redirects.
        async with httpx.AsyncClient(trust_env=False, timeout=None) as client:
            result = await client.request(method, api_origin + path, headers=headers,
                                          content=request.state.body)
    except httpx.RequestError:
        command = (f"python -m service.api --entry-origin {request.state.entry_origin}"
                   f" --api-origin {api_origin}")
        raise HTTPException(503, f"问答服务不可用，已降级为本地浏览。请运行 {command}")
    if result.is_redirect:
        raise HTTPException(503)
    return Response(result.content, result.status_code, media_type="application/json")


def run_listener(entry_origin, api_origin, dispatch, *, backend):
    port(entry_origin)
    port(api_origin)
    if entry_origin == api_origin:
        raise ValueError("listeners must use distinct ports")
    listener = api_origin if backend else entry_origin
    app = FastAPI(openapi_url=None, redirect_slashes=False)

    @app.api_route("/{path:path}", methods=["GET", "HEAD", "POST", "OPTIONS",
                                           "PUT", "PATCH", "DELETE", "TRACE", "CONNECT"])
    async def handle(request: Request):
        try:
            # One deadline, including a slow upload and the entire upstream download.
            async with asyncio.timeout(10):
                request.state.entry_origin = entry_origin
                request.state.body = await validate_request(request, listener, entry_origin)
                return await dispatch(request)
        except TimeoutError:
            return JSONResponse({"detail": "问答请求超时"}, 504,
                                headers={"Connection": "close"})

    uvicorn.run(app, host="127.0.0.1", port=port(listener), proxy_headers=False,
                http="h11", ws="none", access_log=False, log_level="warning")


def public_files(root):
    paths = {"web/index.html", "web/app.js", "web/store.js", "web/paper.css",
             "web/assistant.js"}
    paths.update(f"web/screens/{name}.js" for name in (
        "prologue", "map", "atlas", "river", "brush", "ink", "map_clock",
        "map_routes", "map_notes", "atlas_trail", "river_layout", "lifelines"))
    paths.update(f"web/data/{name}.js" for name in (
        "life_journey", "hbh_overview_data", "hbh_custom_labels", "hbh_atlas_data",
        "hbh_river_data", "hbh_brush_data"))
    manifest = root / "assets/manifest.json"
    if manifest.is_file():
        assets = json.loads(manifest.read_bytes())
        if isinstance(assets, list):
            rows = assets
        elif isinstance(assets, dict) and isinstance(assets.get("assets"), list):
            rows = assets["assets"]
        elif isinstance(assets, dict):
            rows = [row for zone in ("maps", "landscapes", "portraits",
                                     "thumbnails", "artworks", "avatar")
                    for row in assets.get(zone, [])]
        else:
            raise ValueError("invalid assets manifest")
        for row in rows:
            name = row["path"]
            if name.startswith("assets/") and row["status"] == "ok":
                paths.add(name)
    return paths


def serve_entry(root=ROOT, api_origin=API, entry_origin=ENTRY, *, public=None):
    root = Path(root).resolve()
    files = public_files(root) if public is None else set(public)

    async def dispatch(request):
        if route(request) in (HEALTH, ASK):
            return await proxy_api(request, api_origin)
        if request.method not in ("GET", "HEAD"):
            raise HTTPException(404)
        path = request.url.path
        name = "web/index.html" if path == "/" else path[1:]
        if name not in files or ".." in Path(name).parts or "\\" in name or ":" in name:
            raise HTTPException(404)
        file = (root / name).resolve()
        if not file.is_relative_to(root) or not file.is_file():
            raise HTTPException(404)
        return FileResponse(file)

    run_listener(entry_origin, api_origin, dispatch, backend=False)


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--entry-origin", default=ENTRY)
    parser.add_argument("--api-origin", default=API)
    parser.add_argument("--root", default=ROOT, type=Path)
    return vars(parser.parse_args())


if __name__ == "__main__":
    serve_entry(**arguments())
