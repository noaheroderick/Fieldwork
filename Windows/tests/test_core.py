import tempfile
import unittest
from pathlib import Path
from core import Store, empty, merge_activities, normalize, sync_garmin, TOKEN, ACTIVITIES

def activity(id=1, kind="cycling"):
    return {"activityId":id,"activityType":{"typeKey":kind},"activityName":"Ride",
            "startTimeLocal":"2026-12-25 09:00:00","duration":3600,"distance":16093.44,"averageHR":140}

class Tests(unittest.TestCase):
    def test_normalize(self):
        row = normalize(activity())
        self.assertEqual((row["kind"],row["miles"],row["minutes"]),("biking",10,60))
        self.assertEqual(normalize(activity(kind="treadmill_running"))["kind"],"running")
        self.assertIsNone(normalize({"activityId":0}))
    def test_merge_and_ignore(self):
        state=empty()
        merge_activities(state,[activity()])
        state["workouts"][0]["notes"]="Keep"
        merge_activities(state,[activity()])
        self.assertEqual(len(state["workouts"]),1)
        self.assertEqual(state["workouts"][0]["notes"],"Keep")
        state["ignored"].append("garmin:2")
        merge_activities(state,[activity(2)])
        self.assertEqual(len(state["workouts"]),1)
    def test_sync_keeps_manual_and_partial_health(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/"db.json")
            state=empty()
            state["workouts"].append({"id":"manual","source":"Manual"})
            store.write(state)
            def http(path,auth,params=None,post=False):
                if path==TOKEN:
                    self.assertEqual(auth,"ApiKey test")
                    self.assertTrue(post)
                    return {"access_token":"token"}
                self.assertEqual(auth,"Bearer token")
                if path==ACTIVITIES:return [activity()]
                if path.startswith("/sleep"):raise RuntimeError("Unavailable")
                return [{"calendarDate":"2026-12-25","restingHeartRate":55}]
            output=sync_garmin(store,"test",http)
            self.assertEqual(len(output["workouts"]),2)
            self.assertIn("sleep: Unavailable",output["sync"]["message"])
            self.assertEqual(store.read(),output)
            self.assertNotIn("token",store.path.read_text())
    def test_failure_does_not_destroy_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/"db.json")
            initial=empty()
            store.write(initial)
            def http(*args,**kwargs):raise RuntimeError("offline")
            with self.assertRaises(RuntimeError): sync_garmin(store,"test",http)
            self.assertEqual(store.read(),initial)


class GarminTransportTests(unittest.TestCase):
    def test_plain_jwt_and_json_tokens(self):
        from core import decode_response, exchange_key
        jwt = "example.payload.signature"
        self.assertEqual(decode_response(TOKEN, jwt.encode()), jwt)
        self.assertEqual(exchange_key("  test  ", lambda *a, **kw: jwt), "Bearer " + jwt)
        self.assertEqual(exchange_key("test", lambda *a, **kw: {"accessToken": jwt}), "Bearer " + jwt)
        self.assertIsNone(decode_response(ACTIVITIES, b""))
        with self.assertRaises(RuntimeError):
            decode_response(TOKEN, b"<html>not a token</html>")
        with self.assertRaises(RuntimeError):
            exchange_key("ApiKey test", lambda *a, **kw: jwt)

    def test_apply_after_manual_save(self):
        from core import fetch_garmin, apply_garmin
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder)/"db.json")
            store.write(empty())
            def http(path, auth, params=None):
                if path == ACTIVITIES:
                    self.assertIn("startDate", params)
                    return [activity()]
                return None
            payload = fetch_garmin("Bearer fake", "2026-12-20T12:00:00", http)
            # A new training entry was saved while the remote data was in flight.
            local = store.read()
            local["workouts"].append({"id":"manual", "notes":"new during sync"})
            store.write(local)
            result = apply_garmin(store,payload)
            self.assertEqual({w["id"] for w in result["workouts"]}, {"manual", "garmin:1"})
            self.assertEqual(result["workouts"][0]["notes"], "new during sync")

if __name__=="__main__":unittest.main()
