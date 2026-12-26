import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QMessageBox

VERSION = "1.0.3"
REPO = "cxeo22/StunAuto"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
HOME = f"https://github.com/{REPO}/releases"


def candidate(release):
    tag = release.get("tag_name", "")
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        return
    if release.get("draft") or release.get("prerelease"):
        return
    if tuple(map(int, tag[1:].split("."))) <= tuple(map(int, VERSION.split("."))):
        return
    url = f"{HOME}/download/{tag}/StunAuto.exe"
    for asset in release.get("assets", []):
        digest = asset.get("digest") or ""
        if (asset.get("browser_download_url") == url and
                re.fullmatch("sha256:[0-9a-f]{64}", digest) and
                0 < asset.get("size", 0) < 512 * 1024**2):
            return tag, url, digest[7:], asset["size"]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "StunAuto/" + VERSION})
    return urllib.request.urlopen(req, timeout=30)


def download(info, folder):
    tag, url, expected, size = info
    digest = hashlib.sha256()
    with tempfile.NamedTemporaryFile(dir=folder, suffix=".part",delete=False) as dst:
        path = Path(dst.name)
        try:
            with fetch(url) as response:
                while chunk := response.read(1024*1024):
                    if dst.tell()+len(chunk)>size:
                        raise ValueError("Unexpected download size")
                    digest.update(chunk)
                    dst.write(chunk)
            if dst.tell()!=size or digest.hexdigest()!=expected:
                raise ValueError("Update did not match release digest")
        except Exception:
            dst.close()
            path.unlink(missing_ok=True)
            raise
    return path


# Wait for Windows to unlock the running portable executable.
INSTALL = r"""
$ErrorActionPreference = 'Stop'
$src = $env:STUN_STAGE
$dst = $env:STUN_APP
try {
    $file = [IO.File]::OpenRead($src)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $digest = [BitConverter]::ToString($sha.ComputeHash($file)).Replace("-", "") }
    finally { $file.Dispose(); $sha.Dispose() }
    if ($digest -ne $env:STUN_HASH) { throw 'Digest mismatch' }
    for ($i=0; $i -lt 120; $i++) {
        try {
            [IO.File]::Replace($src,$dst,($src + ".previous"))
            [IO.File]::Delete($src + ".previous")
            Start-Process -FilePath $dst
            exit 0
        } catch [IO.IOException] { Start-Sleep -Milliseconds 500 }
    }
    throw 'File still in use'
} catch {
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show('Update could not finish. Download the latest StunAuto.exe from github.com/cxeo22/StunAuto/releases.')
}
"""


class Updates(QObject):
    available = pyqtSignal(object)
    ready = pyqtSignal(object)
    failed = pyqtSignal()

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.available.connect(self.offer)
        self.ready.connect(self.install)
        self.failed.connect(self.error)
        threading.Thread(target=self.check,daemon=True).start()

    def check(self):
        try:
            with fetch(API) as response:
                info = candidate(json.load(response))
            if info:
                self.available.emit(info)
        except Exception:
            return  # Offline use remains available.

    def offer(self,info):
        question = f"Install StunAuto {info[0]} from GitHub? The app will close and reopen. This ends any active scan."
        if QMessageBox.question(self.window,"Update available",question,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.window.setWindowTitle("StunAuto • Downloading " + info[0])
            threading.Thread(target=self.stage,args=(info,),daemon=True).start()

    def stage(self,info):
        try:
            path=download(info,Path(sys.executable).parent)
            self.ready.emit((path,info[2]))
        except Exception:
            self.failed.emit()

    def install(self,staged):
        path,digest=staged
        env=dict(os.environ,STUN_STAGE=str(path),STUN_APP=sys.executable,STUN_HASH=digest,
                 PYINSTALLER_RESET_ENVIRONMENT="1")
        shell=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        try:
            subprocess.Popen([str(shell),"-NoProfile","-NonInteractive","-Command",INSTALL],
                             env=env,creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            path.unlink(missing_ok=True)
            self.error()
            return
        self.window.close()

    def error(self):
        self.window.setWindowTitle("STUN Map • "+VERSION)
        QMessageBox.warning(self.window,"Update unavailable","Could not install the verified update. Download manually from "+HOME)


