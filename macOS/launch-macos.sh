#!/bin/bash
set -eu
cd "$(dirname "$0")"

# Apple's developer tools may provide python3 3.9. Never build with it or
# reuse the old .venv, which may have been created with that interpreter.
python_minor() {
  "$1" -c 'import sys; v = sys.version_info[:2]; sys.exit("unsupported Python") if sys.implementation.name != "cpython" or v not in ((3, 11), (3, 12)) else print("%d.%d" % v)' 2>/dev/null
}

python_bin=""
if [ -n "${FIELDWORK_PYTHON:-}" ]; then
  python_bin="$FIELDWORK_PYTHON"
  version="$(python_minor "$python_bin")" || {
    echo "FIELDWORK_PYTHON must point to CPython 3.12 or 3.11." >&2
    exit 1
  }
else
  for candidate in python3.12 /opt/homebrew/bin/python3.12 /usr/local/bin/python3.12 /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 python3.11 /opt/homebrew/bin/python3.11 /usr/local/bin/python3.11 /Library/Frameworks/Python.framework/Versions/3.11/bin/python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1 && version="$(python_minor "$candidate")"; then
      python_bin="$candidate"
      break
    fi
  done
  if [ -z "$python_bin" ]; then
    echo "Fieldwork needs CPython 3.12 (recommended) or 3.11, not Apple's Python 3.9." >&2
    echo "Install the macOS Python installer from https://www.python.org/downloads/macos/ and rerun this command." >&2
    exit 1
  fi
fi

venv=".venv-macos-$version"
if [ ! -e "$venv" ]; then
  "$python_bin" -m venv "$venv"
fi
if [ ! -x "$venv/bin/python" ] || [ "$(python_minor "$venv/bin/python")" != "$version" ]; then
  echo "The $venv build environment is invalid. Rename that directory and rerun the installer." >&2
  exit 1
fi
echo "Building Fieldwork with Python $version ($venv)"
if [ -d .venv ]; then
  echo "Leaving the previous .venv untouched."
fi

# Updated pip supports current macOS wheel tags. The requirements file forbids
# PyObjC source builds, so an unavailable wheel fails without invoking clang.
"$venv/bin/python" -m pip install --upgrade --only-binary=:all: pip
if ! "$venv/bin/python" -m pip install -r requirements-build.txt; then
  echo "Unable to install build dependencies. Check the pip error above; PyObjC must have a compatible binary wheel." >&2
  exit 1
fi
exec "$venv/bin/python" build_desktop.py "$@"
