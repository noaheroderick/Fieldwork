"""Exercise the installer without installing dependencies or requiring macOS."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STUB = """#!/bin/bash
set -eu
printf '%s\\n' "$*" >> "$CALLS"
if [ "$1" = "-c" ]; then
  case "$FAKE_VERSION" in 3.11|3.12) ;; *) exit 1 ;; esac
  echo "$FAKE_VERSION"
elif [ "$1 $2" = "-m venv" ]; then
  mkdir -p "$3/bin"
  cp "$0" "$3/bin/python"
elif [ "$1 $2" = "-m pip" ]; then
  if [ "${FAIL_DEPS:-0}" = 1 ] && [ "$4" = "-r" ]; then exit 1; fi
elif [ "$1" = "build_desktop.py" ]; then
  exit 0
else
  exit 2
fi
"""


class MacInstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        shutil.copy(ROOT / "launch-macos.sh", self.root)
        self.fake = self.root / "fake-python"
        self.fake.write_text(STUB)
        self.fake.chmod(0o755)
        self.log = self.root / "calls.log"
        (self.root / ".venv").mkdir()
        (self.root / ".venv" / "keep").write_text("old environment")
        self.env = dict(os.environ, FIELDWORK_PYTHON=str(self.fake),
                        CALLS=str(self.log), FAKE_VERSION="3.12")

    def run_installer(self):
        return subprocess.run(["bash", str(self.root / "launch-macos.sh"), "--build-only"],
                              env=self.env, capture_output=True, text=True)

    def test_supported_python_uses_new_venv_and_preserves_old(self):
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / ".venv" / "keep").read_text(), "old environment")
        self.assertTrue((self.root / ".venv-macos-3.12" / "bin" / "python").is_file())
        calls = self.log.read_text()
        self.assertIn("-m pip install --upgrade --only-binary=:all: pip", calls)
        self.assertIn("-m pip install -r requirements-build.txt", calls)
        self.assertIn("build_desktop.py --build-only", calls)
        self.log.write_text("")
        self.assertEqual(self.run_installer().returncode, 0)
        self.assertNotIn("-m venv", self.log.read_text())

    def test_python311_is_supported(self):
        self.env["FAKE_VERSION"] = "3.11"
        self.assertEqual(self.run_installer().returncode, 0)
        self.assertTrue((self.root / ".venv-macos-3.11" / "bin" / "python").is_file())

    def test_python39_rejected_before_dependency_install(self):
        self.env["FAKE_VERSION"] = "3.9"
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CPython 3.12 or 3.11", result.stderr)
        self.assertNotIn("-m pip", self.log.read_text())

    def test_dependency_failure_stops_build(self):
        self.env["FAIL_DEPS"] = "1"
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("compatible binary wheel", result.stderr)
        self.assertNotIn("build_desktop.py", self.log.read_text())

    def test_incomplete_build_environment_is_not_deleted(self):
        (self.root / ".venv-macos-3.12").mkdir()
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Rename that directory", result.stderr)
        self.assertTrue((self.root / ".venv-macos-3.12").is_dir())


if __name__ == "__main__":
    unittest.main()
