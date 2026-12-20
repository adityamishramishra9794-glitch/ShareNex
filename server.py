from __future__ import annotations

import secrets
import threading
import time
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

app = FastAPI(title="FileBridge", version="1.0.0")
_lock = threading.RLock()
_share_root: Path | None = None
_pair_code: str | None = None
_pair_expiry = 0.0
_sessions: set[str] = set()
MAX_UPLOAD_BYTES = 200 * 1024 * 1024


def configure_share(folder: str) -> str:
    global _share_root, _pair_code, _pair_expiry, _sessions
    root = Path(folder).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Choose an existing folder.")
    with _lock:
        _share_root = root
        _pair_code = f"{secrets.randbelow(1_000_000):06d}"
        _pair_expiry = time.time() + 600
        _sessions.clear()
        return _pair_code


def stop_share() -> None:
    global _share_root, _pair_code, _pair_expiry, _sessions
    with _lock:
        _share_root = None
        _pair_code = None
        _pair_expiry = 0.0
        _sessions.clear()


def _root() -> Path:
    with _lock:
        root = _share_root
    if root is None:
        raise HTTPException(503, "Sharing is stopped.")
    return root


def _check_session(token: str | None) -> None:
    if not token:
        raise HTTPException(401, "Pair this device first.")
    with _lock:
        if token not in _sessions:
            raise HTTPException(401, "Session is invalid or revoked.")


def _safe_path(relative: str) -> Path:
    root = _root()
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise HTTPException(400, "Invalid path.") from exc
    current = root
    for part in Path(relative).parts:
        if part in ("", ".", ".."):
            continue
        current = current / part
        if current.is_symlink():
            raise HTTPException(400, "Symbolic links are not shared.")
    return candidate


@app.get("/", response_class=HTMLResponse)
def home():
    web_file = Path(__file__).resolve().parent / "web" / "index.html"
    return web_file.read_text(encoding="utf-8")


@app.get("/api/status")
def status():
    with _lock:
        return {"sharing": _share_root is not None}


@app.post("/api/pair")
def pair(code: str):
    global _pair_code
    with _lock:
        valid = (_pair_code is not None and time.time() <= _pair_expiry
                 and secrets.compare_digest(code, _pair_code))
        if not valid:
            raise HTTPException(403, "Invalid or expired pairing code.")
        token = secrets.token_urlsafe(32)
        _sessions.add(token)
        _pair_code = None
        return {"token": token}


@app.get("/api/files")
def list_files(path: str = "", x_filebridge_token: str | None = Header(default=None)):
    _check_session(x_filebridge_token)
    folder = _safe_path(path)
    if not folder.is_dir():
        raise HTTPException(404, "Folder not found.")
    items = []
    for item in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold())):
        if item.is_symlink():
            continue
        items.append({"name": item.name, "is_dir": item.is_dir(),
                      "size": item.stat().st_size if item.is_file() else 0})
    return {"path": path, "items": items}


@app.get("/api/download")
def download(path: str, x_filebridge_token: str | None = Header(default=None)):
    _check_session(x_filebridge_token)
    target = _safe_path(path)
    if not target.is_file():
        raise HTTPException(404, "File not found.")
    return FileResponse(target, filename=target.name)


@app.post("/api/upload")
async def upload(path: str = "", file: UploadFile = File(...),
                 x_filebridge_token: str | None = Header(default=None)):
    _check_session(x_filebridge_token)
    folder = _safe_path(path)
    if not folder.is_dir():
        raise HTTPException(404, "Destination folder not found.")
    name = Path(file.filename or "upload.bin").name
    if name in ("", ".", ".."):
        raise HTTPException(400, "Invalid filename.")
    target = _safe_path(str(Path(path) / name))
    if target.exists():
        raise HTTPException(409, "A file with that name already exists.")
    total = 0
    try:
        with target.open("xb") as output:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Upload limit is 200 MB.")
                output.write(chunk)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    return {"saved": name, "bytes": total}
