# FileBridge

Permission-based file transfer for devices on a trusted local network.

## Features
- PySide6 desktop host for Windows and Linux.
- Host chooses exactly which folder to share.
- Single-use, six-digit pairing code (10-minute expiry).
- Browser client for Windows, Linux and Android.
- Browse, download and upload files within the selected folder.
- Stop sharing revokes all paired sessions.
- Optional Android WebView client source in `android/`.

## Security scope
This is a local-network starter, not a public-internet service. It does not provide stealth access, remote command execution, screen capture, credential collection, or access outside the folder selected by the host. The current LAN transport uses HTTP; do not expose it to the internet. For remote use, deploy behind a properly configured HTTPS/VPN solution and add stronger account management.

## Run
Python 3.10+ is recommended.

Windows PowerShell:
```powershell
py -m venv .venv
.venv\\Scripts\\Activate.ps1
py -m pip install -r requirements.txt
py desktop.py
```

Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python desktop.py
```

Choose a folder, start sharing, then give the receiving person the displayed LAN URL and pairing code. They open the URL in a browser and enter the code. Both devices must be on the same trusted Wi-Fi/LAN. Stop sharing when finished.

## Build Windows EXE
```powershell
py -m pip install -r requirements.txt
pyinstaller --noconfirm --clean --onefile --windowed --name FileBridge --add-data "filebridge/web;filebridge/web" desktop.py
```
Output: `dist/FileBridge.exe`.

## Build Linux executable
```bash
pyinstaller --noconfirm --clean --onefile --windowed --name FileBridge --add-data "filebridge/web:filebridge/web" desktop.py
```

## Android
Open `android/` in Android Studio, sync Gradle, then Build > Build APK. The Android app asks for the host URL and opens the browser-based pairing/file manager. The Android device must be on the same trusted LAN.

## Checks
```bash
python -m compileall -q desktop.py filebridge
```
