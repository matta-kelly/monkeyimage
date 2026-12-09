"""The tests of chat, with no network and no claude: a fake claude stands in, and a temporary home folder holds the tree.
Run them from the repo: python3 -m unittest discover -s devbox/chat."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHAT = Path(__file__).with_name("chat")

FAKE = """#!/bin/sh
# the fake claude: `agents --json --all` prints $FAKE_SESSIONS; any other call is logged with its folder
if [ "$1" = agents ]; then cat "$FAKE_SESSIONS"; exit 0; fi
printf '%s|%s\\n' "$PWD" "$*" >> "$FAKE_LOG"
echo "started abc123"
"""


class Chat(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"
        (self.home / "lotus" / "landl-lead").mkdir(parents=True)
        (self.home / "lotus" / "tasks").mkdir()
        (self.home / "go").mkdir()
        fake = self.tmp / "claude"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        (self.tmp / "containerenv").write_text("")
        self.sessions = self.tmp / "sessions.json"
        self.log = self.tmp / "log"
        self.set_sessions([])
        self.env = {**os.environ, "HOME": str(self.home), "CHAT_CLAUDE": str(fake),
                    "CHAT_CONTAINERENV": str(self.tmp / "containerenv"),
                    "FAKE_SESSIONS": str(self.sessions), "FAKE_LOG": str(self.log)}

    def set_sessions(self, sessions):
        self.sessions.write_text(json.dumps(sessions))

    def run_chat(self, *args):
        p = subprocess.run([sys.executable, str(CHAT), *args], env=self.env, capture_output=True, text=True)
        return p.returncode, (json.loads(p.stdout) if "--json" in args and p.stdout else p.stdout + p.stderr)

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_open_makes_the_folder_and_starts_the_chat_there(self):
        code, out = self.run_chat("open", "lotus/landl-lead/price-manager", "the brief", "--json")
        folder = self.home / "lotus" / "landl-lead" / "price-manager"
        self.assertEqual((code, out["outcome"]), (0, "created"))
        self.assertTrue(folder.is_dir())
        self.assertEqual(self.calls(), [f"{folder}|--bg -n price-manager the brief"])

    def test_open_a_worker_under_its_pm(self):
        (self.home / "lotus" / "landl-lead" / "price-manager").mkdir()
        code, out = self.run_chat("open", "lotus/landl-lead/price-manager/sweep", "go", "--json")
        self.assertEqual((code, out["outcome"]), (0, "created"))
        self.assertTrue((self.home / "lotus" / "landl-lead" / "price-manager" / "sweep").is_dir())

    def test_open_refuses_a_lead_folder_that_does_not_exist(self):
        code, out = self.run_chat("open", "lotus/pricing-lead/price-manager", "b", "--json")
        self.assertEqual((code, out["outcome"]), (1, "refused"))
        self.assertEqual(self.calls(), [])

    def test_open_refuses_a_folder_that_is_not_a_lead(self):
        code, out = self.run_chat("open", "lotus/tasks/price-manager", "b", "--json")
        self.assertEqual((code, out["outcome"]), (1, "refused"))

    def test_open_outside_the_devbox_is_refused(self):
        self.env["CHAT_CONTAINERENV"] = str(self.tmp / "none")
        code, out = self.run_chat("open", "lotus/landl-lead/price-manager", "b", "--json")
        self.assertEqual((code, out["outcome"]), (1, "refused"))
        self.assertIn("devbox", out["reason"])

    def test_open_again_in_the_same_folder_is_unchanged(self):
        folder = self.home / "lotus" / "landl-lead" / "price-manager"
        self.set_sessions([{"name": "price-manager", "cwd": str(folder), "state": "stopped"}])
        code, out = self.run_chat("open", "lotus/landl-lead/price-manager", "b", "--json")
        self.assertEqual((code, out["outcome"]), (0, "unchanged"))
        self.assertEqual(self.calls(), [])

    def test_open_refuses_a_name_a_running_session_holds_elsewhere(self):
        self.set_sessions([{"name": "price-manager", "cwd": "/elsewhere", "state": "running"}])
        code, out = self.run_chat("open", "lotus/landl-lead/price-manager", "b", "--json")
        self.assertEqual((code, out["outcome"]), (1, "refused"))

    def test_a_bad_path_is_a_usage_error(self):
        code, _ = self.run_chat("open", "lotus/price-manager", "b")
        self.assertEqual(code, 2)

    def test_resume_starts_the_last_session_of_that_name_in_its_folder(self):
        old, new = self.tmp / "old", self.tmp / "new"
        old.mkdir()
        new.mkdir()
        self.set_sessions([
            {"name": "bay-model", "cwd": str(old), "state": "done", "sessionId": "s-old", "startedAt": 1},
            {"name": "bay-model", "cwd": str(new), "state": "stopped", "sessionId": "s-new", "startedAt": 2}])
        code, out = self.run_chat("resume", "bay-model", "go on", "--json")
        self.assertEqual((code, out["outcome"]), (0, "created"))
        self.assertEqual(self.calls(), [f"{new}|--resume s-new --bg go on"])

    def test_resume_of_a_chat_whose_folder_is_gone_fails_and_says_why(self):
        self.set_sessions([{"name": "bay-model", "cwd": str(self.tmp / "gone"), "state": "stopped", "sessionId": "s"}])
        code, out = self.run_chat("resume", "bay-model", "go", "--json")
        self.assertEqual((code, out["outcome"]), (1, "failed"))
        self.assertEqual(self.calls(), [])

    def test_resume_of_a_running_chat_is_unchanged(self):
        self.set_sessions([{"name": "bay-model", "cwd": "/x", "state": "running", "sessionId": "s"}])
        code, out = self.run_chat("resume", "bay-model", "go", "--json")
        self.assertEqual((code, out["outcome"]), (0, "unchanged"))
        self.assertEqual(self.calls(), [])

    def test_resume_of_an_unknown_name_is_not_found(self):
        code, out = self.run_chat("resume", "nobody", "go", "--json")
        self.assertEqual((code, out["outcome"]), (1, "not_found"))

    def test_ls_shows_the_tree_with_its_sessions_and_what_is_outside(self):
        pm = self.home / "lotus" / "landl-lead" / "price-manager"
        pm.mkdir()
        self.set_sessions([{"name": "price-manager", "cwd": str(pm), "state": "idle", "kind": "background"},
                           {"name": "stray", "cwd": str(self.home), "state": "idle", "kind": "interactive"}])
        code, out = self.run_chat("ls", "--json")
        self.assertEqual(code, 0)
        folders = [(r["depth"], Path(r["folder"]).name, [s["name"] for s in r["sessions"]]) for r in out["tree"]]
        self.assertEqual(folders, [(1, "lotus", []), (2, "landl-lead", []), (3, "price-manager", ["price-manager"])])
        self.assertEqual([s["name"] for s in out["outside"]], ["stray"])

    def pm(self, name="price-manager"):
        folder = self.home / "lotus" / "landl-lead" / name
        folder.mkdir()
        return folder

    def test_close_stops_the_chat_and_removes_its_empty_folder(self):
        folder = self.pm()
        self.set_sessions([{"name": "price-manager", "id": "p1", "cwd": str(folder), "state": "idle"}])
        code, out = self.run_chat("close", "price-manager", "--json")
        self.assertEqual((code, out["outcome"]), (0, "updated"))
        self.assertFalse(folder.exists())
        self.assertEqual(self.calls(), [f"{Path.cwd()}|stop p1"])

    def test_close_refuses_a_folder_that_still_holds_files_and_lists_them(self):
        folder = self.pm()
        (folder / "report.md").write_text("x")
        self.set_sessions([{"name": "price-manager", "id": "p1", "cwd": str(folder), "state": "stopped"}])
        code, out = self.run_chat("close", "price-manager", "--json")
        self.assertEqual((code, out["outcome"], out["holds"]), (1, "refused", ["report.md"]))
        self.assertTrue(folder.exists())
        self.assertEqual(self.calls(), [])

    def test_close_refuses_a_lead_folder(self):
        lead = self.home / "lotus" / "landl-lead"
        self.set_sessions([{"name": "landl-lead", "cwd": str(lead), "state": "idle"}])
        code, out = self.run_chat("close", "landl-lead", "--json")
        self.assertEqual((code, out["outcome"]), (1, "refused"))
        self.assertTrue(lead.exists())

    def test_close_of_a_closed_chat_is_unchanged(self):
        self.set_sessions([{"name": "price-manager", "cwd": str(self.home / "lotus" / "landl-lead" / "price-manager"),
                            "state": "stopped"}])
        code, out = self.run_chat("close", "price-manager", "--json")
        self.assertEqual((code, out["outcome"]), (0, "unchanged"))

    def test_help_lists_the_commands(self):
        code, out = self.run_chat("help")
        self.assertEqual(code, 0)
        for command in ("chat ls", "chat open", "chat resume", "chat close"):
            self.assertIn(command, out)


if __name__ == "__main__":
    unittest.main()
