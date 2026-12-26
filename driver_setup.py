"""First-run setup. The driver is fetched from its publisher, never bundled."""
import ctypes
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import urllib.request

from PyQt6.QtCore import QObject, pyqtSignal

URL = "https://npcap.com/dist/npcap-1.90.exe"
SHA256 = "682b57e1c05ef375931975c9d6ded40888f4bfdf9f4b11571e654f962f1199b6"
DLL = Path(os.environ["SystemRoot"]) / "System32/Npcap/wpcap.dll"


def installed():
    if not DLL.is_file():
        return False
    try:
        ctypes.CDLL(str(DLL)).pcap_open_live
        return True
    except (OSError, AttributeError):
        return False


def fetch_installer(folder):
    request = urllib.request.Request(URL, headers={"User-Agent":"StunAuto (+https://github.com/cxeo22/StunAuto)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read(8*1024*1024)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected Npcap installer checksum")
    path = Path(folder)/"npcap-1.90.exe"
    path.write_bytes(data)
    return path


def launch(path):
    # Use the Windows shell so the publisher's normal setup and UAC are visible.
    shell = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    script = """
    $ErrorActionPreference = 'Stop'
    $process = Start-Process -FilePath $env:STUN_NPCAP_SETUP -Wait -PassThru
    exit $process.ExitCode
    """
    return subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", script],
                          env=dict(os.environ, STUN_NPCAP_SETUP=str(path)),
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode


def prepare(report):
    if installed():
        return ""
    report("Downloading Npcap from npcap.com…")
    try:
        with tempfile.TemporaryDirectory(prefix="StunAuto-",ignore_cleanup_errors=True) as folder:
            installer = fetch_installer(folder)
            report("Complete Npcap setup in the Windows installer.")
            code = launch(installer)
            if code in (3010,1641):
                return "Restart Windows to finish Npcap setup."
            if installed():
                return ""
            return "Setup did not finish. Retry or install Npcap from npcap.com."
    except ValueError:
        return "Verification failed. Installer blocked. Visit npcap.com."
    except OSError:
        return "Could not download or open setup. Check your connection or visit npcap.com."


class DriverSetup(QObject):
    progress = pyqtSignal(str)
    finished = pyqtSignal(str)

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        self.finished.emit(prepare(self.progress.emit))
