"""Desktop entry point. Frozen distributions include the local web assets."""
from pathlib import Path
import sys
import logging
import subprocess
from core import Api, Store, data_path

def main():
    import webview
    assets = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "web"
    if not all((assets / file).is_file() for file in ("index.html", "app.js", "logic.js", "style.css")):
        raise RuntimeError("Fieldwork web assets are missing. Reinstall the complete app.")
    if "--check" in sys.argv:
        from core import credential_store
        credential_store()
        if sys.platform == "darwin":
            # Verify the native backend and its bundled Objective-C bindings.
            from webview.platforms import cocoa  # noqa: F401
        import certifi
        assert Path(certifi.where()).is_file()
        return
    api = Api(Store(data_path() / "training.json"))
    webview.create_window("Fieldwork — Training Studio", str(assets / "index.html"),
                          js_api=api, width=1250, height=820, min_size=(840, 600))
    # Do not silently fall back to legacy MSHTML on Windows.
    webview.start(gui="edgechromium" if sys.platform == "win32" else None, debug=False)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        folder = data_path()
        folder.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=folder / "startup.log", level=logging.ERROR)
        logging.exception("Fieldwork startup failed")
        message = "Fieldwork could not start. See startup.log in " + str(folder)
        if "--check" in sys.argv:
            print(message, file=sys.stderr)
        elif sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, "Fieldwork", 0x10)
        elif sys.platform == "darwin":
            subprocess.run(["osascript", "-e", 'display alert "Fieldwork could not start" message "See startup.log in Library/Application Support/Fieldwork."'], check=False)
        else:
            print(message, file=sys.stderr)
        sys.exit(1)
