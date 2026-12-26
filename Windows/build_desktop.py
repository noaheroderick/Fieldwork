"""Build on the target OS; install a reusable desktop application for the current user."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform == "win32"

def build():
    if not (IS_MAC or IS_WIN):
        raise SystemExit("Build Fieldwork on macOS or Windows; PyInstaller cannot cross-compile.")
    backend = "macOS" if IS_MAC else "Windows"
    gui = "cocoa" if IS_MAC else "edgechromium"
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
            "--windowed", "--name", "Fieldwork", "--distpath", str(DIST),
            "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
            "--add-data", str(ROOT / "web") + ":web",
            "--collect-all", "webview", "--copy-metadata", "keyring",
            "--hidden-import", "keyring.backends." + backend,
            "--hidden-import", "webview.platforms." + gui,
            "--collect-data", "certifi"]
    if IS_MAC:
        args += ["--osx-bundle-identifier", "com.fieldwork.training"]
    subprocess.run(args + [str(ROOT / "app.py")], cwd=ROOT, check=True)
    package = DIST / ("Fieldwork.app" if IS_MAC else "Fieldwork")
    executable = package / ("Contents/MacOS/Fieldwork" if IS_MAC else "Fieldwork.exe")
    if not executable.is_file():
        raise RuntimeError("Desktop executable was not built.")
    subprocess.run([str(executable), "--check"], check=True, timeout=60)
    return package

def replace_install(package, destination):
    """Stage first, then swap; retain the old install if the swap fails."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".fieldwork-install-", dir=destination.parent) as tmp:
        staged = Path(tmp) / destination.name
        backup = Path(tmp) / "previous"
        if IS_MAC:
            subprocess.run(["ditto", str(package), str(staged)], check=True)
        else:
            shutil.copytree(package, staged)
        if destination.exists():
            destination.rename(backup)
        try:
            staged.rename(destination)
        except OSError:
            if backup.exists():
                backup.rename(destination)
            raise

def install(package):
    if IS_MAC:
        destination = Path.home() / "Applications" / "Fieldwork.app"
        replace_install(package, destination)
        subprocess.run(["open", str(destination)], check=True)
    else:
        destination = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Fieldwork"
        replace_install(package, destination)
        exe = destination / "Fieldwork.exe"
        start_menu = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs"
        start_menu.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, FIELDWORK_SHORTCUT=str(start_menu / "Fieldwork.lnk"),
                   FIELDWORK_EXE=str(exe), FIELDWORK_INSTALL=str(destination))
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                        '$ErrorActionPreference = "Stop"; $w = New-Object -ComObject WScript.Shell; '
                        '$s = $w.CreateShortcut($env:FIELDWORK_SHORTCUT); '
                        '$s.TargetPath = $env:FIELDWORK_EXE; $s.WorkingDirectory = $env:FIELDWORK_INSTALL; '
                        '$s.Description = "Fieldwork Training Studio"; $s.Save()'],
                       env=env, check=True)
        subprocess.Popen([str(exe)], cwd=destination)
    print("Installed Fieldwork at", destination)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-only", action="store_true", help="Build a portable native package without installing")
    options = parser.parse_args()
    package = build()
    if not options.build_only:
        install(package)
