# WiFi Share

A local network server for transferring photos and videos between iPhone and MacBook over WiFi. No cables, no cloud, no apps — just a webpage in Safari.

## Requirements

- Python via [uv](https://docs.astral.sh/uv/) (already set up)
- MacBook and iPhone on the same WiFi network

## Start the server

```bash
cd ~/Desktop/sharing-inside-wifi-network
uv run python main.py
```

The terminal will print something like:

```
Network: https://192.168.2.116:8000
```

Open that URL in Safari on your iPhone. The MacBook must stay on and connected to WiFi while you use it.

### First time only — trust the certificate on iPhone

The server uses HTTPS with a self-signed certificate (required for bulk download to Camera Roll). The first time you connect, Safari will warn you:

1. Open `https://192.168.x.x:8000` in Safari
2. Tap **Show Details** → **visit this website** → **Visit Website**
3. Reload the page — the warning won't appear again

The certificate is regenerated automatically if your local IP changes (e.g. after a router restart). If that happens, repeat the trust step once.

## Upload (iPhone → MacBook/Hard Drive)

1. Open the Network URL in Safari on your iPhone
2. Go to the **Upload** tab
3. Choose a destination:
   - **External Hard Drive** — auto-detects mounted drives under `/Volumes/`
   - **MacBook Folder** — defaults to `~/iPhone_Uploads`, editable
   - **Custom Path** — type any absolute path
4. Choose upload mode:
   - **Quick Upload** — opens camera roll, select files, uploads everything immediately with a progress bar
   - **Review & Upload** — shows each photo/video one by one; tap **Upload** to send it (starts uploading immediately in background) or **Skip** to discard it, then moves to the next

Files are saved flat into the chosen folder. If a file with the same name already exists, a counter is appended (e.g. `photo_1.jpg`).

## Download (MacBook/Hard Drive → iPhone Camera Roll)

1. Go to the **Download** tab
2. Choose the source folder (same options as upload)
3. Tap **Browse Files** — a grid of thumbnails appears
4. Tap any file to open it fullscreen, then:
   - **Images**: long-press → "Add to Photos" — saves to Camera Roll
   - **Videos**: use the native video player controls → "Save to Camera Roll"

## External hard drive tips

- Plug in the drive before starting the server (or tap "Browse Files" / re-select destination after plugging in — volumes are fetched on page load)
- On macOS, drives mount under `/Volumes/DriveName`
- If no drives appear in the dropdown, make sure the drive is mounted and readable in Finder

## Stopping the server

Press `Ctrl+C` in the terminal.

## Project structure

```
sharing-inside-wifi-network/
├── main.py               # FastAPI server
├── templates/
│   └── index.html        # Web UI (upload + download)
├── cert.pem              # SSL certificate (auto-generated)
├── key.pem               # SSL private key (auto-generated)
├── progress.json         # Smart Transfer session state
├── pyproject.toml        # uv project + dependencies
└── uv.lock
```

## Dependencies

- `fastapi` — web framework
- `uvicorn` — ASGI server
- `python-multipart` — required for file uploads in FastAPI
