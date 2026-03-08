import os
import json
import socket
import subprocess
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel
from typing import List
import uvicorn

app = FastAPI()

PROGRESS_FILE = Path("progress.json")


def load_session() -> dict:
    if PROGRESS_FILE.exists():
        with open(PROGRESS_FILE) as f:
            return json.load(f)
    return {"started": None, "uploaded": [], "skipped": []}


def save_session(session: dict):
    with open(PROGRESS_FILE, "w") as f:
        json.dump(session, f, indent=2)


class FileCheck(BaseModel):
    name: str
    size: int

class DuplicateCheckRequest(BaseModel):
    destination: str
    files: List[FileCheck]


class RecordRequest(BaseModel):
    filename: str
    decision: str  # "upload" or "skip"


@app.get("/session")
async def get_session():
    return load_session()


@app.post("/session/reset")
async def reset_session():
    session = {"started": datetime.now().isoformat(), "uploaded": [], "skipped": []}
    save_session(session)
    return session


@app.post("/session/record")
async def record_decision(req: RecordRequest):
    if req.decision not in ("upload", "skip"):
        raise HTTPException(status_code=400, detail="decision must be 'upload' or 'skip'")
    session = load_session()
    if session["started"] is None:
        session["started"] = datetime.now().isoformat()
    if req.decision == "upload":
        if req.filename not in session["uploaded"]:
            session["uploaded"].append(req.filename)
    else:
        if req.filename not in session["skipped"]:
            session["skipped"].append(req.filename)
    save_session(session)
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
async def index():
    with open("templates/index.html", "r") as f:
        return f.read()


@app.get("/volumes")
async def list_volumes():
    volumes_path = Path("/Volumes")
    if not volumes_path.exists():
        return {"volumes": []}
    volumes = [
        str(v) for v in volumes_path.iterdir()
        if v.is_dir() and v.name != "Macintosh HD"
    ]
    return {"volumes": volumes}


@app.post("/check-duplicates")
async def check_duplicates(req: DuplicateCheckRequest):
    dest = Path(req.destination).expanduser()
    if not dest.exists() or not dest.is_dir():
        return {"duplicates": []}
    # Index existing files by lowercase stem (handles HEIC→JPG conversion)
    existing_stems = {f.stem.lower() for f in dest.iterdir() if f.is_file()}
    duplicates = []
    for f in req.files:
        stem = Path(f.name).stem.lower()
        if stem in existing_stems:
            duplicates.append(f.name)
    return {"duplicates": duplicates}


@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    destination: str = Form(...),
):
    dest_path = Path(destination).expanduser()
    if not dest_path.exists():
        try:
            dest_path.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Cannot create destination: {e}")

    if not dest_path.is_dir():
        raise HTTPException(status_code=400, detail="Destination is not a directory")

    file_path = dest_path / file.filename
    # Avoid overwriting: append a counter if file exists
    if file_path.exists():
        stem = file_path.stem
        suffix = file_path.suffix
        counter = 1
        while file_path.exists():
            file_path = dest_path / f"{stem}_{counter}{suffix}"
            counter += 1

    try:
        with open(file_path, "wb") as f:
            while chunk := await file.read(1024 * 1024):  # 1MB chunks
                f.write(chunk)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")

    return {"filename": file_path.name, "saved_to": str(file_path)}


@app.get("/files")
async def list_files(path: str):
    dir_path = Path(path).expanduser()
    if not dir_path.exists() or not dir_path.is_dir():
        raise HTTPException(status_code=400, detail="Path does not exist or is not a directory")

    files = []
    for f in sorted(dir_path.iterdir()):
        if f.is_file() and not f.name.startswith("."):
            suffix = f.suffix.lower()
            if suffix in {".jpg", ".jpeg", ".png", ".gif", ".heic", ".webp", ".mp4", ".mov", ".avi", ".mkv", ".m4v"}:
                files.append({"name": f.name, "path": str(f), "size": f.stat().st_size})
    return {"files": files}


@app.get("/download")
async def download_file(path: str):
    file_path = Path(path).expanduser()
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(file_path), filename=file_path.name)


CERT_FILE = Path("cert.pem")
KEY_FILE  = Path("key.pem")
CERT_IP_FILE = Path(".cert_ip")


def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def ensure_ssl_cert(local_ip: str) -> bool:
    """Generate SSL cert if missing or IP changed. Returns True if regenerated."""
    stored_ip = CERT_IP_FILE.read_text().strip() if CERT_IP_FILE.exists() else None
    if CERT_FILE.exists() and KEY_FILE.exists() and stored_ip == local_ip:
        return False
    print("  Generating SSL certificate...")
    subprocess.run([
        "openssl", "req", "-x509", "-newkey", "rsa:2048",
        "-keyout", str(KEY_FILE), "-out", str(CERT_FILE),
        "-days", "3650", "-nodes",
        "-subj", "/CN=wifishare",
        "-addext", f"subjectAltName=IP:{local_ip},IP:127.0.0.1"
    ], check=True, capture_output=True)
    CERT_IP_FILE.write_text(local_ip)
    return True


if __name__ == "__main__":
    local_ip = get_local_ip()
    cert_new = ensure_ssl_cert(local_ip)

    print(f"\n  Server running!")
    print(f"  Local:   https://localhost:8000")
    print(f"  Network: https://{local_ip}:8000")
    if cert_new:
        print(f"\n  First time setup — trust the certificate on iPhone:")
        print(f"  1. Open https://{local_ip}:8000 in Safari")
        print(f"  2. Tap 'Show Details' → 'visit this website' → 'Visit Website'")
        print(f"  3. Reload the page — done, no warning next time")
    print(f"\n  Open the Network URL on your iPhone\n")
    uvicorn.run("main:app", host="0.0.0.0", port=8000,
                ssl_keyfile=str(KEY_FILE), ssl_certfile=str(CERT_FILE),
                reload=False)
