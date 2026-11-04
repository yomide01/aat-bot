"""The YouTube login: persistence between runs, fallback between saved tokens, and honest reporting when it is dead."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from aat.core import state_store, token_store
from aat.core.config import settings
from aat.posting import youtube
from aat.telegram.format import build_started_message


class FakeRemote:
    """In-memory stand-in for the bot-state branch."""
    def __init__(self):
        self.files, self.writes = {}, 0

    def read(self, path, token, branch=None):
        return self.files.get(path)

    def write(self, path, text, token, message, branch=None):
        self.files[path] = text
        self.writes += 1


class Persistence(unittest.TestCase):
    def setUp(self):
        self.remote = FakeRemote()
        tmp = Path(tempfile.mkdtemp()) / "tokens.json"
        self.patches = [
            mock.patch.object(settings, "YOUTUBE_CLIENT_SECRET", "client-secret"),
            mock.patch.object(settings, "GITHUB_TOKEN", "gh"),
            mock.patch.object(settings, "YOUTUBE_REFRESH_TOKEN", "env-refresh"),
            mock.patch.object(settings, "YOUTUBE_ACCESS_TOKEN", "env-access"),
            mock.patch.object(token_store, "LOCAL_TOKEN_FILE", tmp),
            mock.patch.object(state_store, "read_text", self.remote.read),
            mock.patch.object(state_store, "write_text", self.remote.write),
            mock.patch("httpx.Client", side_effect=RuntimeError("no network in tests")),
        ]
        for p in self.patches:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self.patches])

    def test_new_login_is_saved_encrypted_on_the_state_branch(self):
        token_store.save_tokens({"access_token": "A1", "refresh_token": "R1"})
        stored = self.remote.files[token_store.REMOTE_TOKEN_PATH]
        self.assertNotIn("R1", stored)                       # never readable in the public repo
        self.assertEqual(token_store.remote_tokens()["refresh_token"], "R1")

    def test_unchanged_refresh_token_does_not_create_a_commit_every_run(self):
        token_store.save_tokens({"access_token": "A1", "refresh_token": "R1"})
        token_store.save_tokens({"access_token": "A2", "refresh_token": "R1"})
        self.assertEqual(self.remote.writes, 1)
        token_store.save_tokens({"access_token": "A3", "refresh_token": "R2"})
        self.assertEqual(self.remote.writes, 2)

    def test_next_run_on_a_fresh_machine_gets_the_newest_login_first(self):
        token_store.save_tokens({"access_token": "A1", "refresh_token": "R1"})
        token_store.LOCAL_TOKEN_FILE.unlink()                # simulate a brand-new runner
        self.assertEqual(token_store.load_tokens()["refresh_token"], "R1")
        self.assertEqual(token_store.refresh_candidates(), ["R1", "env-refresh"])
        self.assertEqual(token_store.refresh_candidates("R1"), ["R1", "env-refresh"])   # no duplicates

    def test_repository_secret_still_works_when_nothing_was_saved(self):
        self.assertEqual(token_store.refresh_candidates(), ["env-refresh"])
        self.assertEqual(token_store.load_tokens()["refresh_token"], "env-refresh")


class FakeHttp:
    """httpx.Client stand-in for Google's token endpoint: only 'alive' tokens work."""
    def __init__(self, alive):
        self.alive = alive

    def __call__(self, *a, **k):
        return self

    def __enter__(self): return self
    def __exit__(self, *a): return False

    def post(self, url, data=None, **k):
        ok = data["refresh_token"] in self.alive
        body = {"access_token": "fresh-access"} if ok else {"error": "invalid_grant", "error_description": "Token has been expired or revoked."}
        return mock.Mock(json=lambda: body)


class Client(unittest.TestCase):
    def make(self, candidates, alive):
        patches = [mock.patch.object(youtube, "refresh_candidates", lambda explicit="": candidates),
                   mock.patch.object(youtube, "save_tokens", lambda *a, **k: None),
                   mock.patch.object(youtube.httpx, "Client", FakeHttp(alive))]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        return youtube.YouTubeShortsClient(client_id="id", client_secret="secret", access_token="stale", refresh_token="x")

    def test_falls_back_to_the_next_saved_token_when_the_first_is_dead(self):
        c = self.make(["dead", "alive"], alive={"alive"})
        self.assertTrue(c.ensure_valid_token())
        self.assertEqual((c.refresh_token, c.access_token, c.last_auth_error), ("alive", "fresh-access", ""))

    def test_dead_login_is_reported_not_hidden(self):
        c = self.make(["dead1", "dead2"], alive=set())
        self.assertFalse(c.ensure_valid_token())
        self.assertEqual(c.access_token, "")                  # no more pointless calls with a stale token
        self.assertEqual(c.last_auth_error, "Token has been expired or revoked.")
        res = c.fetch_channel_analytics()
        self.assertIs(res["connected"], False)
        self.assertIn("expired or revoked", res["auth_error"])
        up = c.upload_short(Path("/nonexistent.mp4"), "t", "d", [], "23")
        self.assertFalse(up["ok"]); self.assertIn("/login", up["error"])


class Message(unittest.TestCase):
    def test_lost_access_is_never_shown_as_zero_subscribers(self):
        m = build_started_message("Wholesome Moments", "Ranking X", {"connected": False}, {"findings": []}, {"active_model": "gemini-3.6-flash"}, 10.0, youtube_ok=False)
        # print("\n" + m)
        self.assertIn("YouTube access lost", m); self.assertIn("/login", m)
        for bad in ("0 subs", "0 views", "0 Shorts", "No published Shorts"):
            self.assertNotIn(bad, m)

    def test_normal_message_unchanged(self):
        a = {"subscribers": 6, "total_views": 10805, "total_videos": 4, "recent_videos": []}
        m = build_started_message("N", "T", a, {"findings": ["Reach ok"]}, {"ranking_tactic": "x"}, 9.0)
        self.assertIn("📊 6 subs · 10,805 views · 4 Shorts", m)


if __name__ == "__main__":
    unittest.main()
