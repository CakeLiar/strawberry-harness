"""Runs the install commands exactly as the README prints them.

By default "GitHub" is a local copy of this repository. With STRAWBERRY_LIVE=1 the same
commands go to the real one.
"""
import json
import os
import re
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = os.environ.get("STRAWBERRY_LIVE") == "1"
with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
    PART = f.read().split("## Install\n")[1].split("## Updates")[0]
ALL, OPENCODE, CLAUDE, CLONE, REMOVE, USE = re.findall(r"```sh\n(.*?)```", PART, re.S)


class Home:
    def __init__(self, d):
        self.d = str(d)
        self.env = {"HOME": self.d, "PATH": "/usr/bin:/bin:/usr/local/bin", "LANG": "C.UTF-8",
                    "GIT_CONFIG_NOSYSTEM": "1"}
        for k in ("HTTPS_PROXY", "https_proxy", "SSL_CERT_FILE", "CURL_CA_BUNDLE",
                  "GIT_SSL_CAINFO"):
            if k in os.environ:
                self.env[k] = os.environ[k]
        if not LIVE:
            hub = self.d + "/hub"
            shutil.copytree(ROOT, hub, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", ".pytest_cache"))
            self.run("cd hub && git init -q -b main . && git add -A && git -c user.name=t "
                     "-c user.email=t@t commit -qm first")
            self.run("git config --global url.file://%s.insteadOf "
                     "https://github.com/CakeLiar/strawberry-harness.git" % hub)

    def run(self, c, code=0):
        if not LIVE:
            c = c.replace("https://raw.githubusercontent.com/CakeLiar/strawberry-harness/main",
                          "file://%s/hub" % self.d)
        r = subprocess.run(["/bin/sh", "-c", c], cwd=self.d, env=self.env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = r.stdout.decode()
        assert r.returncode == code and "Traceback" not in out, out
        return out

    def has(self, *p):
        return os.path.exists(os.path.join(self.d, *p))

    opencode = property(lambda s: s.has(".config/opencode/skills/strawberry-matrix/SKILL.md") and
                        s.has(".config/opencode/plugins/strawberry-update.js"))
    claude = property(lambda s: s.has(".claude/skills/strawberry-matrix/SKILL.md") and
                      s.has(".claude/settings.json"))


@pytest.fixture
def h(tmp_path):
    return Home(tmp_path)


def test_one_line_finds_the_apps(h):
    assert "Found neither" in h.run(ALL, code=1)
    os.makedirs(h.d + "/.claude")
    h.run(ALL)
    assert h.claude and not h.opencode
    os.makedirs(h.d + "/.config/opencode", exist_ok=True)
    h.run(ALL)
    assert h.claude and h.opencode


def test_one_app_only(h):
    h.run(OPENCODE)
    assert h.opencode and not h.has(".claude")


def test_the_other_app_only(h):
    h.run(CLAUDE)
    assert h.claude and not h.has(".config/opencode")


def test_clone_first_then_use_it_then_remove_it(h):
    h.run(CLONE)
    assert h.claude and h.opencode
    assert "PROJECT HALTED" in h.run(USE)
    out = h.run(REMOVE)
    assert "The clone is still at" in out
    assert not h.has(".config/opencode/skills/strawberry-matrix")
    assert not h.has(".config/opencode/plugins/strawberry-update.js")
    assert not h.has(".claude/skills/strawberry-matrix")
    assert json.load(open(h.d + "/.claude/settings.json")) == {}
    assert h.has("question-matrix"), "the research stays"
    h.run(REMOVE)


def test_running_it_again_is_safe(h):
    h.run(OPENCODE)
    h.run(OPENCODE)
    assert not h.has(".config/opencode/skill-backups")


def test_uninstall_keeps_an_edited_copy(h):
    h.run(OPENCODE)
    with open(h.d + "/.config/opencode/skills/strawberry-matrix/SKILL.md", "a") as f:
        f.write("MINE")
    assert "edited copy is kept" in h.run(REMOVE)


def test_a_folder_in_the_way_is_not_touched(h):
    os.makedirs(h.d + "/.strawberry-harness")
    with open(h.d + "/.strawberry-harness/mine.txt", "w") as f:
        f.write("x")
    assert "is not a clone" in h.run(OPENCODE, code=1)
    assert h.has(".strawberry-harness/mine.txt")


def test_wrong_word(h):
    assert "usage" in h.run(OPENCODE.replace("opencode", "emacs"), code=2)
