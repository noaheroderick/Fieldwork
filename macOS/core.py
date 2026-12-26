"""Local-first storage, Garmin adapter and workout normalization."""
import datetime as dt
import json
import math
import ssl
import time
import re
import os
from pathlib import Path
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request

SERVICE = "Fieldwork"
BASE = "https://personal.connectapi.garmin.com"
TOKEN = "/personalapitoken-service/personal-api/personal-api-key/token"
ACTIVITIES = "/activitylist-service/activities/search/activities"
LOCK = threading.RLock()

def credential_store():
    # Select the OS vault explicitly, including inside a frozen app.
    import sys
    import keyring
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring
        keyring.set_keyring(Keyring())
    elif sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring
        keyring.set_keyring(WinVaultKeyring())
    return keyring

def data_path():
    import sys
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Fieldwork"
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Fieldwork"
    return Path.home() / ".local/share/fieldwork"

def empty():
    return dict(version=1, workouts=[], plans=[], routines=[], health={}, goals={}, profile={},
                ignored=[], sync={"last": None, "message": "Not connected"})

class Store:
    def __init__(self, path):
        self.path = Path(path)
    def read(self):
        with LOCK:
            if not self.path.exists():
                return empty()
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("version") != 1:
                raise ValueError("Unsupported data version")
            return {**empty(), **data}
    def write(self, data):
        if data.get("version") != 1:
            raise ValueError("Unsupported data version")
        with LOCK:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(dir=self.path.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as file:
                    json.dump(data, file, indent=2, allow_nan=False)
                os.replace(name, self.path)
            finally:
                if os.path.exists(name):
                    os.unlink(name)
            return data

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def decode_response(path, body):
    """Token endpoint can return a bare JWT instead of a JSON document."""
    if not body.strip():
        if path == TOKEN:
            raise RuntimeError("Garmin token response was empty.")
        return None
    try:
        return json.loads(body)
    except (ValueError, UnicodeError):
        if path == TOKEN:
            try:
                token = body.decode("ascii").strip()
            except UnicodeError:
                token = ""
            if re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token):
                return token
        raise RuntimeError("Garmin returned an unexpected response format.") from None

def request(path, auth, params=None, post=False):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": auth, "Accept": "*/*"},
                                 data=b"" if post else None, method="POST" if post else "GET")
    try:
        # Bundled CA certificates avoid missing trust roots on python.org macOS installs.
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
        opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=context))
        with opener.open(req, timeout=10) as response:
            return decode_response(path, response.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise RuntimeError("Garmin rate limit reached; try again later.") from None
        if exc.code in (401, 403):
            stage = "Personal API key rejected (expired, revoked or invalid)" if path == TOKEN else "Access to this Garmin resource denied"
            raise RuntimeError(f"{stage} (HTTP {exc.code}).") from None
        raise RuntimeError(f"Garmin {'token exchange' if path == TOKEN else 'data request'} returned HTTP {exc.code}.") from None
    except (OSError, ValueError):
        raise RuntimeError("Garmin network or TLS connection failed. Check internet access and try again.") from None

def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None

def normalize(item):
    kind = item.get("activityType") or {}
    key = kind.get("typeKey", "") if isinstance(kind, dict) else str(kind)
    category = ("running" if "running" in key or "treadmill" in key else
                "biking" if "cycling" in key or "biking" in key else
                "strength" if "strength" in key else "other")
    date = item.get("startTimeLocal") or item.get("startTimeGMT") or ""
    if not item.get("activityId") or len(date) < 10:
        return None
    try:
        dt.date.fromisoformat(date[:10])
    except ValueError:
        return None
    distance = number(item.get("distance"))
    duration = number(item.get("duration"))
    return dict(id="garmin:" + str(item["activityId"]), source="Garmin Connect",
                title=item.get("activityName") or key or "Activity", date=date[:10],
                time=date[11:16], kind=category,
                miles=round(distance / 1609.344, 3) if distance is not None else None,
                minutes=round(duration / 60, 2) if duration is not None else None,
                hr=number(item.get("averageHR")), elevation=number(item.get("elevationGain")),
                cadence=number(item.get("averageBikingCadenceInRevPerMinute")),
                rideType=("indoor" if "indoor" in key or "virtual" in key else "outdoor" if category=="biking" else None),
                notes="", exercises=[])

def merge_activities(state, items):
    byid = {w["id"]: w for w in state["workouts"]}
    ignored = set(state["ignored"])
    for item in items:
        row = normalize(item)
        if row and row["id"] not in ignored:
            previous = byid.get(row["id"], {})
            row["notes"] = previous.get("notes", "")
            row["exercises"] = previous.get("exercises", [])
            if previous.get("rideType") and previous["rideType"] != "unknown":
                row["rideType"] = previous["rideType"]
            byid[row["id"]] = row
    state["workouts"] = list(byid.values())

def exchange_key(key, http=request):
    key = key.strip() if isinstance(key, str) else ""
    if not key:
        raise RuntimeError("Add a Garmin Personal API key in Settings.")
    if any(c.isspace() for c in key):
        raise RuntimeError("Paste only the Personal API key, without spaces or an authorization prefix.")
    token = http(TOKEN, "ApiKey " + key, post=True)
    access = token if isinstance(token, str) else (
        token.get("access_token") or token.get("accessToken") if isinstance(token, dict) else None)
    if not isinstance(access, str) or not access.strip() or any(c.isspace() for c in access.strip()):
        raise RuntimeError("Garmin did not return a usable access token.")
    return "Bearer " + access.strip()

def fetch_garmin(auth, last=None, http=request):
    today = dt.date.today()
    since = today - dt.timedelta(days=14)
    # Bounded pagination, preserving previously imported history.
    items = []
    params = {}
    if last:
        try:
            # A generous overlap picks up delayed uploads and changed workouts.
            earliest = min(today, dt.date.fromisoformat(last[:10])) - dt.timedelta(days=30)
            params = {"startDate": str(earliest), "endDate": str(today)}
        except (ValueError, TypeError):
            pass
    normalized = set()
    for start in range(0, 1000, 100):
        page = http(ACTIVITIES, auth, {**params, "start": start, "limit": 100})
        if page is None:
            break
        if not isinstance(page, list):
            raise RuntimeError("Garmin activity response format was unexpected.")
        fresh = [row for row in page if isinstance(row, dict) and row.get("activityId") not in normalized]
        if not fresh:
            break
        normalized.update(row.get("activityId") for row in fresh)
        items.extend(fresh)
        if len(page) < 100:
            break
    health = {}
    warnings = []
    endpoints = [
        ("hrv", "/hrv-service/hrv/daily/" + str(since) + "/" + str(today), None),
        ("sleep", "/sleep-service/sleep/dailySleepSummariesByDate",
         {"startDate": str(since), "endDate": str(today)}),
        ("resting", "/usersummary-service/usersummary/daily", {"calendarDate": str(today)}),
    ]
    for metric, path, params in endpoints:
        try:
            raw = http(path, auth, params)
            health[metric] = raw
        except RuntimeError as exc:
            warnings.append(metric + ": " + str(exc))
            if "rate limit" in str(exc):
                break
    return {"items": items, "health": health, "warnings": warnings}

def apply_garmin(store, payload):
    items, health, warnings = payload["items"], payload["health"], payload["warnings"]
    with LOCK:
        state = store.read()
        merge_activities(state, items)
        state["health"].update(health)
        state["sync"] = {"last": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                         "message": "Activities synced" + ("; " + " ".join(warnings) if warnings else "")}
        return store.write(state)

def sync_garmin(store, key, http=request):
    return apply_garmin(store, fetch_garmin(exchange_key(key, http), store.read()["sync"].get("last"), http))

class Api:
    def __init__(self, store):
        self.store = store
        self._auth = None
        self._auth_at = 0
        self._pending = None
        self._sync_lock = threading.Lock()
        self._generation = 0
    def load(self):
        return self.store.read()
    def save(self, data):
        return self.store.write(data)
    def connection(self):
        try:
            keyring = credential_store()
            return {"connected": bool(keyring.get_password(SERVICE, "garmin"))}
        except Exception:
            return {"connected": False, "error": "OS credential store unavailable."}
    def set_key(self, key):
        try:
            keyring = credential_store()
            key = key.strip()
            if key:
                # Verify before replacing an existing working key.
                auth = exchange_key(key)
                keyring.set_password(SERVICE, "garmin", key)
                self._auth, self._auth_at = auth, time.monotonic()
            else:
                if keyring.get_password(SERVICE, "garmin"):
                    keyring.delete_password(SERVICE, "garmin")
                self._auth = None
            self._generation += 1
            self._pending = None
            result = self.connection()
            if key and not result.get("connected"):
                result["error"] = "The OS vault did not retain the key. Check credential store permissions."
            return result
        except RuntimeError as exc:
            return {**self.connection(), "error": str(exc)}
        except Exception:
            return {**self.connection(), "error": "Could not update OS credential store."}
    def fetch_sync(self):
        if not self._sync_lock.acquire(blocking=False):
            return {"error": "A Garmin sync is already running."}
        try:
            keyring = credential_store()
            generation = self._generation
            if not self._auth or time.monotonic() - self._auth_at > 23 * 3600:
                self._auth = exchange_key(keyring.get_password(SERVICE, "garmin"))
                self._auth_at = time.monotonic()
            try:
                payload = fetch_garmin(self._auth, self.store.read()["sync"].get("last"))
            except RuntimeError as exc:
                if "HTTP 401" not in str(exc):
                    raise
                self._auth = exchange_key(keyring.get_password(SERVICE, "garmin"))
                self._auth_at = time.monotonic()
                payload = fetch_garmin(self._auth, self.store.read()["sync"].get("last"))
            if generation != self._generation:
                return {"error": "Garmin connection changed. Sync again."}
            self._pending = payload
            return {"ready": True}
        except RuntimeError as exc:
            return {"error": str(exc)}
        except Exception:
            return {"error": "Sync failed. Cached data was retained; check your connection and key."}
        finally:
            self._sync_lock.release()
    def apply_sync(self):
        if self._pending is None:
            return {"error": "No completed Garmin sync to apply."}
        payload, self._pending = self._pending, None
        return {"data": apply_garmin(self.store, payload)}
    def discard_sync(self):
        self._pending = None
        self._generation += 1
        return True
    def export_data(self):
        import webview
        paths = webview.windows[0].create_file_dialog(webview.FileDialog.SAVE, save_filename="fieldwork-backup.json")
        if paths:
            Path(paths if isinstance(paths, str) else paths[0]).write_text(json.dumps(self.store.read(), indent=2), encoding="utf-8")
            return True
        return False
    def restore_data(self):
        import webview
        paths = webview.windows[0].create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False,
                                                     file_types=("Fieldwork JSON (*.json)",))
        if not paths:
            return None
        data = json.loads(Path(paths if isinstance(paths, str) else paths[0]).read_text(encoding="utf-8"))
        expected = empty()
        if not isinstance(data, dict) or any(k not in data or type(data[k]) is not type(v) for k,v in expected.items()):
            raise ValueError("Invalid Fieldwork backup")
        return self.store.write(data)
