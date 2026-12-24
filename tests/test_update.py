"""Updates, against a real git remote on disk."""
import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.environ.get("MATRIX_PYTHON", sys.executable)


class Box:
    def __init__(self, d):
        self.d = str(d)
        self.env = dict(os.environ, HOME=self.d, STRAWBERRY_HARNESS_HOME="",
                        GIT_CONFIG_GLOBAL=os.devnull, PATH=os.environ["PATH"])
        self.env.pop("STRAWBERRY_NO_UPDATE", None)
        self.work, self.clone = self.d + "/work", self.d + "/.strawberry-harness"
        shutil.copytree(ROOT, self.work, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", ".pytest_cache", "example"))
        self.sh("git init -q -b main . && git add -A", self.work)
        self.commit("first")
        self.sh("git init -q --bare -b main hub.git")
        self.sh("git remote add origin %s/hub.git && git push -q origin main" % self.d, self.work)
        self.sh("git clone -q hub.git .strawberry-harness")
        self.sh("%s %s/strawberry-matrix/scripts/update.py install opencode claude"
                % (PY, self.clone))
        self.skill = self.d + "/.config/opencode/skills/strawberry-matrix"
        self.proj = self.d + "/p"
        os.makedirs(self.proj)

    def sh(self, c, cwd=None, code=0):
        r = subprocess.run(c, shell=True, cwd=cwd or self.d, env=self.env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = r.stdout.decode()
        assert code is None or r.returncode == code, out
        assert "Traceback" not in out, out
        return out

    def commit(self, title):
        self.sh("git add -A && git -c user.name=t -c user.email=t@t commit -q -m '%s'" % title,
                self.work)

    def push(self, title, path="strawberry-matrix/SKILL.md", add="\nnew line\n"):
        with open(os.path.join(self.work, path), "a") as f:
            f.write(add)
        self.commit(title)
        self.sh("git push -q origin main", self.work)

    def up(self, args, code=0):
        return self.sh("%s %s/scripts/update.py %s" % (PY, self.skill, args), code=code)

    def new(self, q="Does rain raise sales?"):
        return self.sh("%s %s/scripts/matrix.py new '%s'" % (PY, self.skill, q), self.proj)

    def has(self, text, app=".config/opencode"):
        with open("%s/%s/skills/strawberry-matrix/SKILL.md" % (self.d, app)) as f:
            return text in f.read()


@pytest.fixture
def b(tmp_path):
    return Box(tmp_path)


def test_nothing_new_is_silent(b):
    assert b.up("check").startswith("UP_TO_DATE")
    assert b.new().startswith("Opened")


def test_new_commits_are_announced_and_pulled_on_request(b):
    b.push("Sharper grill")
    out = b.new()
    assert "UPDATE_AVAILABLE" in out and "Sharper grill" in out and "ASK THE PERSON" in out
    assert not b.has("new line"), "nothing changes before the answer"
    assert "UPDATED" in b.up("apply")
    assert b.has("new line") and b.has("new line", ".claude")
    assert b.up("check").startswith("UP_TO_DATE")
    assert not os.path.exists(b.d + "/.config/opencode/skill-backups"), "no needless backups"


def test_auto_pulls_and_opens_the_project_with_the_new_code(b):
    b.up("auto on")
    p = "strawberry-matrix/scripts/sm_core.py"
    t = open(os.path.join(b.work, p)).read()
    open(os.path.join(b.work, p), "w").write(t.replace("uses words nobody has settled",
                                                       "HAS NEW WORDING"))
    b.push("New wording")
    out = b.new()
    assert "UPDATED" in out and "New wording" in out
    assert "HAS NEW WORDING" in out and out.count("Opened") == 1


def test_an_open_project_is_never_touched(b):
    b.new()
    b.up("auto on")
    b.push("Later rules")
    b.sh("%s %s/scripts/matrix.py next" % (PY, b.skill), b.proj)
    b.sh("%s %s/scripts/matrix.py say hello" % (PY, b.skill), b.proj)
    assert not b.has("new line")


def test_a_broken_version_never_replaces_a_working_one(b):
    b.up("auto on")
    b.push("Oops", "strawberry-matrix/scripts/sm_core.py", "\nthis is not python\n")
    out = b.new()
    assert "does not work here" in out and "Opened" in out
    assert "not python" not in open(b.skill + "/scripts/sm_core.py").read()
    assert b.sh("git rev-list --count HEAD", b.clone).strip() == "1", "the clone stays too"


def test_offline_is_not_up_to_date(b):
    shutil.move(b.d + "/hub.git", b.d + "/gone.git")
    out = b.up("check", code=1)
    assert out.startswith("CHECK_FAILED") and "UP_TO_DATE" not in out
    out = b.new()
    assert "CHECK_FAILED" in out and "Opened" in out


def test_edits_to_the_installed_copy_are_kept(b):
    with open(b.skill + "/SKILL.md", "a") as f:
        f.write("MY EDIT")
    b.push("Change")
    b.up("apply")
    d = b.d + "/.config/opencode/skill-backups"
    assert "MY EDIT" in open(os.path.join(d, os.listdir(d)[0], "SKILL.md")).read()
    assert b.has("new line") and not b.has("MY EDIT")


def test_a_clone_with_own_work_is_left_alone(b):
    with open(b.clone + "/README.md", "a") as f:
        f.write("mine")
    b.push("Change")
    assert "unsaved changes" in b.up("apply", code=1)
    b.sh("git -c user.name=t -c user.email=t@t commit -qam mine", b.clone)
    assert "not on GitHub" in b.up("apply", code=1)
    assert not b.has("new line")


def test_later_and_never(b):
    b.push("One")
    assert "1 day," in b.up("later")
    assert "UPDATE_AVAILABLE" not in b.new()
    assert "2 days" in b.up("later")
    assert "UPDATE_AVAILABLE" in b.up("check"), "asking always answers"
    b.push("Two")
    assert "UPDATE_AVAILABLE" in b.new("Does snow raise sales?"), "a newer push asks again"
    b.up("never")
    assert "UPDATE_AVAILABLE" not in b.new("Does wind raise sales?")


def test_a_copy_without_a_clone_works_and_says_nothing(b):
    os.remove(b.d + "/.config/strawberry-harness/install.json")
    assert b.new().startswith("Opened")
    assert "cannot update itself" in b.up("check", code=1)


def test_a_manual_pull_is_finished_by_apply(b):
    b.push("By hand")
    b.sh("git pull -q", b.clone)
    b.up("apply")
    assert b.has("new line")


# ------------------------------------------------------------ session start
def test_session_start_is_silent_without_news(b):
    assert b.up("hook claude") == "" and b.up("hook") == ""


def test_session_start_announces_new_commits(b):
    b.push("Sharper grill")
    x = json.loads(b.up("hook claude"))
    assert x["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    c = x["hookSpecificOutput"]["additionalContext"]
    assert "Sharper grill" in c and "ASK THE PERSON" in c and "new commits" in x["systemMessage"]
    assert "ASK THE PERSON" in b.up("hook") and not b.has("new line")


def test_session_start_pulls_when_auto_is_on(b):
    b.up("auto on")
    b.push("Sharper grill")
    c = json.loads(b.up("hook claude"))["hookSpecificOutput"]["additionalContext"]
    assert "UPDATED" in c and "Sharper grill" in c and b.has("new line")
    assert b.up("hook claude") == ""


def test_an_open_project_holds_back_the_pull_but_not_the_news(b):
    b.new()
    b.up("auto on")
    b.push("Other rules")
    out = b.up("hook")
    assert "Pulling waits" in out and "Other rules" in out and not b.has("new line")
    d = b.proj + "/question-matrix/does-rain-raise-sales/state.json"
    os.utime(d, (1, 1))
    assert "UPDATED" in b.up("hook") and b.has("new line")


def test_offline_is_said_once_a_day(b):
    shutil.move(b.d + "/hub.git", b.d + "/gone.git")
    assert "CHECK_FAILED" in b.up("hook")
    assert b.up("hook") == ""


SET = "/.claude/settings.json"


def test_claude_settings_keep_everything_else(b):
    b.up("session off")
    mine = {"model": "x", "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command":
            "echo hi"}]}], "Stop": [{"hooks": []}]}, "\u0645": "\u062d"}
    with open(b.d + SET, "w") as f:
        json.dump(mine, f)
    b.up("session on")
    s = json.load(open(b.d + SET))
    assert [h["hooks"][0]["command"] for h in s["hooks"]["SessionStart"]][0] == "echo hi"
    assert len(s["hooks"]["SessionStart"]) == 2 and s["model"] == "x"
    b.up("session on")
    assert json.load(open(b.d + SET)) == s, "twice changes nothing"
    b.up("session off")
    assert json.load(open(b.d + SET)) == mine


def test_the_command_in_claude_settings_runs(b):
    b.push("Sharper grill")
    s = json.load(open(b.d + SET))
    out = b.sh(s["hooks"]["SessionStart"][0]["hooks"][0]["command"], b.proj)
    assert "Sharper grill" in json.loads(out)["hookSpecificOutput"]["additionalContext"]


def test_unreadable_settings_are_not_touched(b):
    b.up("session off")
    with open(b.d + SET, "w") as f:
        f.write("{ // a comment\n}")
    assert "not changed" in b.up("session on", code=1)
    assert open(b.d + SET).read() == "{ // a comment\n}"


def test_a_hook_the_person_removed_stays_removed(b):
    with open(b.d + SET, "w") as f:
        f.write("{}")
    p = b.d + "/.config/opencode/plugins/strawberry-update.js"
    os.remove(p)
    b.push("More")
    b.up("apply")
    assert json.load(open(b.d + SET)) == {} and not os.path.exists(p)


NODE = """
import p from "%s"
let h, log = []
const ctx = {session: {get: async ({sessionID}) => ({id: sessionID, parentID: sessionID === "sub" ? "a" : undefined}),
  hook: async (n, f) => { h = f; log.push(n); return {dispose() { log.push("off") }} }}}
const off = await p.setup(ctx)
const go = async (id, roles) => { const e = {sessionID: id, messages: roles.map((role) => ({role})), system: []}; await h(e); return e.system }
log.push(await go("a", ["user"]), await go("a", ["user", "assistant", "tool"]), await go("sub", ["user"]), await go("old", ["user", "assistant", "user"]))
await off()
console.log(JSON.stringify(log))
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_opencode_plugin_tells_new_sessions_only(b):
    b.push("Sharper grill")
    with open(b.d + "/t.mjs", "w") as f:
        f.write(NODE % (b.d + "/.config/opencode/plugins/strawberry-update.js"))
    name, one, again, sub, old, off = json.loads(b.sh("node --no-warnings t.mjs"))
    assert name == "context" and off == "off"
    assert "Sharper grill" in one[0]["text"] and one[0]["type"] == "text"
    assert again == one, "the same words on every request of the session"
    assert sub == [] and old == []
