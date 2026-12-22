"""Verify portable release contents and the checksum manifest."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import __version__


def main():
    dist = ROOT / "dist"
    setup = f"EndfieldHUD-Setup-{__version__}.exe"
    portable = f"EndfieldHUD-{__version__}-win-x64.zip"
    lines = (dist / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
    assert lines == [hashlib.sha256((dist / name).read_bytes()).hexdigest() + "  " + name
                     for name in (setup, portable)]
    with zipfile.ZipFile(dist / portable) as archive:
        assert archive.testzip() is None
        names = set(archive.namelist())
        for name in names:
            path = PurePosixPath(name)
            assert path.parts[0] == "EndfieldHUD" and ".." not in path.parts
            assert not set(path.parts) & {"data","work","signing","backups","__pycache__"}, path
            assert path.suffix.lower() not in {".pfx",".key",".pem",".cer",".bat",".ps1",".log"}, path
            assert path.name not in {"config.json","agenda.json","location.json","sensors.json"}, path
            if not name.endswith('/'):
                assert archive.read(name) == (dist / path).read_bytes()
        for name in ("EndfieldHUD.exe","PRIVACY.md","NOTICE","LICENSE","THIRD-PARTY-NOTICES.md",
                     "_internal/web/index.html","_internal/web/style.css","_internal/web/app.js",
                     "_internal/tools/panel/panel.dll","_internal/tools/panel/WebView2Loader.dll",
                     "_internal/tools/panel/MicrosoftEdgeWebview2Setup.exe",
                     "_internal/soundcard/mediafoundation.py.h","_internal/config-public.json"):
            assert "EndfieldHUD/"+name in names, name
        cfg = json.loads(archive.read("EndfieldHUD/_internal/config-public.json"))
        assert cfg["weather"]["latitude"] is None and cfg["weather"]["longitude"] is None
        assert cfg["host"] == "127.0.0.1" and cfg["weather"]["city"] == ""
        assert not cfg["afterburner"]["auto_start"]
        print(f"Verified setup, ZIP, SHA-256 and {len(names)} archive entries for {__version__}.")


if __name__ == "__main__":
    main()
