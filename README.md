# Fieldwork
Personal training desktop app for running, biking, strength, and recovery.

Fieldwork now builds a standalone desktop package with a bundled Python runtime and local assets. It uses the OS webview (Cocoa WebKit or Edge WebView2) and retains the version 1 training data format.

## Install or upgrade

Close any running copy of Fieldwork before installing. The first installation or upgrade builds the app and may take several minutes. Install Python 3.11 or 3.12 from https://www.python.org/downloads/ and Git for a local build. For a native build artifact, see below.

### macOS (Apple silicon or Intel)

Install **CPython 3.12 (recommended) or 3.11** using the [macOS Python installer](https://www.python.org/downloads/macos/). Apple’s bundled Python 3.9 is not supported. Open Terminal. If you already have a checkout, run `git pull` from the repository root instead of cloning again.

```sh
git clone https://github.com/noaheroderick/Fieldwork.git
cd Fieldwork/macOS
bash launch-macos.sh
```

The installer automatically selects a supported interpreter, creates a separate versioned build environment, upgrades pip, and installs PyObjC from binary wheels rather than compiling it against Xcode. An old `.venv` left by a failed install is ignored, so you do not need to delete it. If Python is installed in a custom location, run `FIELDWORK_PYTHON=/full/path/to/python3.12 bash launch-macos.sh`.

The installer builds and checks `dist/Fieldwork.app`, installs it to `~/Applications/Fieldwork.app`, and opens it. **After closing Fieldwork, reopen it using Finder → Go → Go to Folder → `~/Applications` → Fieldwork.app.** You can also search Spotlight for Fieldwork or keep it in the Dock. No checkout, Terminal, or Python dependency installation is needed for ordinary launches. The locally built bundle is not Developer ID signed/notarized for distribution.

### Windows 10/11

Install the Microsoft Edge WebView2 Evergreen Runtime if not already installed: https://developer.microsoft.com/microsoft-edge/webview2/

Open Command Prompt. For an existing checkout, run `git pull` from the repository root instead of cloning again.

```bat
git clone https://github.com/noaheroderick/Fieldwork.git
cd Fieldwork\Windows
launch-windows.bat
```

The installer builds and checks a complete `dist/Fieldwork/` executable folder, installs it in `%LOCALAPPDATA%\Programs\Fieldwork`, creates a Start menu shortcut, and opens the application. **After closing Fieldwork, open Start and search for Fieldwork.** The executable and its accompanying files must stay together; no Python or Terminal is needed to run the installed copy. The local executable is unsigned.

### Downloadable packages

The macOS workflow also builds a native ZIP on macOS pull requests to catch installation and packaging failures before merging. From the completed Actions run, download the Fieldwork-macOS artifact. You can also run the appropriate **macOS** or **Windows** workflow manually from the GitHub Actions tab, then download the native ZIP artifact if the workflow succeeds. You can also build locally with `bash launch-macos.sh --build-only` or `launch-windows.bat --build-only` from the matching platform directory. The local Mac build matches the machine architecture; the hosted macOS build targets Apple silicon. On Windows extract the complete folder before starting the EXE. For CI artifacts, move the extracted app or folder to a permanent location. Use the local install commands above for permanent installation and the Windows Start menu entry.

If startup fails, check `startup.log` in the same Fieldwork data folder listed below. If an installer reports a build failure, retain the terminal error text. Do not share personal API keys or training records.

## Garmin and Peloton

1. Open Garmin Connect on the web and follow Garmin's [Personal API setup](https://developer.garmin.com/gc-developer-program/personal/personal-api/). Create a personal API key and keep it private.
2. Open Fieldwork → Settings → Set key. Paste only the Personal API key, without an authorization prefix. Fieldwork verifies the key by exchanging it for an access token before saving it to macOS Keychain or Windows Credential Manager. Never commit it or paste it into GitHub.
3. Press Sync Garmin. Fieldwork also starts a background sync after opening when configured. You can navigate and edit workouts while the network request runs; incoming data waits until edits finish. Garmin must have received the device workout first.
4. In the Peloton app, enable Garmin Connect under connected apps/permissions, including **Write to Garmin Connect**. Complete a treadmill workout or ride and confirm it appears in Garmin before syncing Fieldwork.
5. Review possible duplicate workouts in Settings. You can keep both or merge notes and sets into one entry.

Garmin adapter uses documented Personal API token and activity endpoints, plus best-effort sleep, HRV, daily summary endpoints. The token exchange now accepts plain text JWTs and JSON responses, requests an API-compatible media type, and reports token rejection separately from data/network errors. If the token is rejected with HTTP 401, check the key expiry or regenerate it in Garmin Connect. If the OS credential store rejects access, check its permissions. Live account testing is still needed. Missing metrics stay blank, and partial errors are shown. The initial activity import is bounded to at most 1,000 recent activities; it does not retrieve FIT stream data. See the [Garmin endpoint reference](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/). Peloton imports depend on the upstream Garmin export, and may be labeled Garmin Connect rather than Peloton. Manual entry works without either service.

## Training features
- Overview: weekly workouts, run and ride distance, consistency, planned sessions, race goal and available wearable trends.
- Running: race date, distance, goal time and derived pace, manual/imported history, weekly distance graph and editable planned mileage.
- Biking: indoor/outdoor rides, distance, duration, average speed, optional cadence, goals and weekly mileage chart.
- Strength: reusable routines, exercise names, set count, reps per set, working weight, progress charts and optional custom primary muscle.
- Recovery: interactive front/back muscle diagram; coarse recent activity load estimates, not exact muscle recovery or medical guidance. Rest and coach guidance remain important. Green does not determine readiness; transparent means no relevant logged activity.
- Calendar: editable planned sessions, races/goals, completed workouts and rest days.
- Settings: optional profile, secure Garmin key, backup/restore and delete controls.

Data is stored locally in `~/Library/Application Support/Fieldwork/training.json` on Mac and `%LOCALAPPDATA%\Fieldwork\training.json` on Windows. The file is private to your OS account subject to OS filesystem settings; it is not independently encrypted. Backups contain health and training data and should be treated as private. Credentials are separate from backups. No cloud service or analytics is required.

## Validation
From either platform directory:

```sh
python -m unittest discover -s tests
node tests/logic.test.js
node tests/sync-ui.test.js
```

The first command uses Python standard library; the second requires Node. Optional UI smoke test: install Playwright and Chromium, then run from the source checkout with the project root on PYTHONPATH (for example `PYTHONPATH=. python3 tests/ui_smoke.py` on Mac). Core unit tests, JS logic/syntax checks, a 15,000-workout duplicate matching fixture, and the background sync UI regression passed in the development environment. Native package compilation/reopening, actual platform windows, and live Garmin/Peloton connection still require testing on their target OS/account.

## Project layout
- `macOS/`: self-contained Mac source and installer.
- `Windows/`: self-contained Windows source and installer.
- `.github/workflows/`: platform validation and optional package builds.

`app.py` is the desktop entry point; `core.py` manages storage and Garmin; `web/` contains the shared UI; `tests/` contains fixture-based tests. Make changes to the shared files on both platform directories to preserve feature parity.
