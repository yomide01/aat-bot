"""Project-level checks: the package imports cleanly, the CLI starts, and bot state lives on its own branch."""
import base64, importlib, json, os, pkgutil, subprocess, sys, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import aat
from aat.core import state_store
from aat.core.config import settings


class Package(unittest.TestCase):
    def test_every_module_imports(self):
        names = [m.name for m in pkgutil.walk_packages(aat.__path__, "aat.")]
        self.assertGreater(len(names), 25)
        for n in names:
            importlib.import_module(n)

    def test_cli_runs_as_a_module(self):
        sub_env = dict(os.environ); sub_env["PYTHONPATH"] = str(ROOT / "src"); out = subprocess.run([sys.executable, "-m", "aat", "--help"], capture_output=True, text=True, env=sub_env)
        self.assertEqual(out.returncode, 0, out.stderr)
        for action in ("prepare", "announce", "watch", "daily"):
            self.assertIn(action, out.stdout)

    def test_no_leftovers_from_the_old_layout(self):
        for p in list((ROOT / "src").rglob("*.py")) + list((ROOT / "tests").glob("*.py")) + list((ROOT / ".github").rglob("*.yml")):
            text = p.read_text(encoding="utf-8", errors="ignore")
            for old in ("backend.app", "backend/", "scripts/run_pipeline", "funny_scorer", "creator_brain", "gh_files", "real_compiler", "cross_platform"):
                if p.name == "test_project.py":
                    continue
                self.assertNotIn(old, text, f"{old} still referenced in {p}")


class FakeClient:
    """Minimal stand-in for httpx.Client that records requests to the GitHub contents API."""
    def __init__(self, existing=None, branch_exists=True):
        self.calls, self.existing, self.branch_exists = [], existing, branch_exists

    def __enter__(self): return self
    def __exit__(self, *a): return False

    def get(self, url, headers=None, params=None):
        self.calls.append(("GET", url, params))
        r = mock.Mock()
        if "/git/ref/heads/bot-state" in url:
            r.status_code = 200 if self.branch_exists else 404
        elif "/git/ref/heads/main" in url:
            r.status_code = 200; r.json.return_value = {"object": {"sha": "abc"}}
        elif url.endswith("/repos/" + settings.GITHUB_REPO):
            r.status_code = 200; r.json.return_value = {"default_branch": "main"}
        elif self.existing is not None and self.branch_exists:
            r.status_code = 200; r.json.return_value = {"sha": "oldsha", "content": base64.b64encode(self.existing.encode()).decode()}
        else:
            r.status_code = 404
        return r

    def put(self, url, headers=None, json=None):
        self.calls.append(("PUT", url, json)); return mock.Mock(raise_for_status=lambda: None)

    def post(self, url, headers=None, json=None):
        self.calls.append(("POST", url, json)); return mock.Mock(raise_for_status=lambda: None)


class StateBranch(unittest.TestCase):
    def test_state_is_read_from_the_state_branch_not_main(self):
        c = FakeClient(existing='{"status": "posted"}')
        with mock.patch.object(state_store.httpx, "Client", lambda **k: c):
            self.assertEqual(state_store.read_json("data/pending/state.json", "tok"), {"status": "posted"})
        self.assertEqual(c.calls[0][2], {"ref": "bot-state"})

    def test_writes_go_to_the_state_branch_and_keep_the_file_sha(self):
        c = FakeClient(existing="{}")
        with mock.patch.object(state_store.httpx, "Client", lambda **k: c):
            state_store.write_json("data/reports/last_run.json", {"a": 1}, "tok", "chore(state): update")
        put = next(x for x in c.calls if x[0] == "PUT")
        self.assertEqual(put[2]["branch"], "bot-state"); self.assertEqual(put[2]["sha"], "oldsha")
        self.assertEqual(json.loads(base64.b64decode(put[2]["content"])), {"a": 1})

    def test_missing_state_branch_is_created_from_the_default_branch(self):
        c = FakeClient(existing=None, branch_exists=False)
        with mock.patch.object(state_store.httpx, "Client", lambda **k: c):
            state_store.write_text("data/x.json", "{}", "tok", "msg")
        post = next(x for x in c.calls if x[0] == "POST")
        self.assertEqual(post[2], {"ref": "refs/heads/bot-state", "sha": "abc"})

    def test_no_token_means_no_network(self):
        self.assertIsNone(state_store.read_text("data/x.json", ""))
        with self.assertRaises(RuntimeError):
            state_store.write_text("data/x.json", "{}", "", "m")


if __name__ == "__main__":
    unittest.main()


class Workflows(unittest.TestCase):
    """The workflow files must stay in sync with the code they call."""

    @classmethod
    def setUpClass(cls):
        import yaml
        cls.flows = {p.name: yaml.safe_load(p.read_text(encoding="utf-8", errors="ignore")) for p in (ROOT / ".github" / "workflows").glob("*.yml")}

    def test_all_workflows_parse_and_have_jobs(self):
        self.assertEqual(set(self.flows), {"daily-run.yml", "approval-check.yml", "ci.yml", "gemini-diagnostics.yml", "youtube-diagnostics.yml"})
        for name, flow in self.flows.items():
            self.assertTrue(flow["jobs"], name)

    def test_every_cli_action_used_by_a_workflow_exists(self):
        import re
        from aat import cli
        actions = {a for a in re.findall(r"--action (\w+)", (ROOT / ".github/workflows/daily-run.yml").read_text(encoding="utf-8", errors="ignore") + (ROOT / ".github/workflows/approval-check.yml").read_text(encoding="utf-8", errors="ignore"))}
        src = Path(cli.__file__).read_text(encoding="utf-8", errors="ignore")
        self.assertTrue(actions >= {"prepare", "announce", "watch"})
        for a in actions:
            self.assertIn(f'"{a}"', src)

    def test_artifact_name_matches_what_the_approval_code_downloads(self):
        daily = (ROOT / ".github/workflows/daily-run.yml").read_text(encoding="utf-8", errors="ignore")
        approval = (ROOT / "src/aat/orchestrator/approval.py").read_text(encoding="utf-8", errors="ignore")
        self.assertIn("name: aat-pending", daily)
        self.assertIn('"aat-pending"', approval)

    def test_scheduled_jobs_have_write_access_for_state(self):
        for name in ("daily-run.yml", "approval-check.yml"):
            self.assertEqual(self.flows[name]["permissions"]["contents"], "write")
