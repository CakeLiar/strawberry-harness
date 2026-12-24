"""Drives the real command line, the way a model would."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "strawberry-matrix", "scripts", "matrix.py")
sys.path.insert(0, os.path.dirname(CLI))
import sm_core as C  # noqa: E402

PY = os.environ.get("MATRIX_PYTHON", sys.executable)


class Run:
    def __init__(self, d):
        self.d, self.n = str(d), 0

    def __call__(self, *args, ok=True):
        r = subprocess.run([PY, CLI] + list(args), cwd=self.d, capture_output=True, text=True,
                           env=dict(os.environ, STRAWBERRY_NO_UPDATE="1"))
        self.code, self.out = r.returncode, r.stdout + r.stderr
        assert "Traceback" not in self.out, self.out
        if ok:
            assert r.returncode == 0, "%s\n%s" % (args, self.out)
        return self.out

    def file(self, cmd, obj, ok=True):
        self.n += 1
        p = os.path.join(self.d, "in%d.json" % self.n)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
        return self(cmd, p, ok=ok)

    def refused(self, cmd, obj, words, code=None):
        out = self.file(cmd, obj, ok=False)
        assert self.code in ((2, 3, 4) if code is None else (code,)), out
        assert words in out, out
        return out

    def say(self, t):
        return self("say", t).split()[-1]

    @property
    def path(self):
        with open(os.path.join(self.d, "question-matrix", "current")) as f:
            return os.path.join(self.d, "question-matrix", f.read().strip())

    @property
    def st(self):
        with open(os.path.join(self.path, "state.json"), encoding="utf-8") as f:
            return json.load(f)

    @property
    def ev(self):
        return C.evaluate(self.st)

    def plain(self, *ws):
        t = self.say("These are plain: " + ", ".join(ws))
        self.file("define", {"plain": {"words": list(ws), "turn": t}})


def g(premises=(), cat="holds", ans="holds", **kw):
    x = {"objection": "Someone could say this was never a real question",
         "premises": [{"text": p, "result": r, "why": "seen in the pilot data already"}
                      for p, r in premises],
         "category": {"result": cat, "why": "the thing can have this property"},
         "answerable": {"result": ans, "why": "a count of posts would show it",
                        "answers": ["yes", "no"]}}
    if not premises:
        x["no_premises_because"] = "it only asks whether something is so"
    x.update(kw)
    return x


ROOT_Q = "Does posting at night raise saves on short videos?"


def to_parts(r, parts, premises=None, defs=(), notice=""):
    """Main question settled and grilled, parts added, grilled and compared."""
    r("new", ROOT_Q, "--notice", notice)
    t = r.say("Night means between 22:00 and 04:00 where the viewer lives. A save is a "
              "viewer pressing the bookmark button. Short is under sixty seconds.")
    r.file("define", {"definitions": [
        {"term": "short", "means": "under sixty seconds", "turn": t},
        {"term": "night", "means": "between 22:00 and 04:00 where the viewer lives", "turn": t},
        {"term": "saves", "means": "a viewer pressing the bookmark button", "turn": t}]})
    r.plain("posting", "raise", "videos")
    r.file("grill", {"Q1": g()})
    r.file("add", {"questions": [{"text": p, "why": "a part of the main question"}
                                 for p in parts]})
    for term, means in defs:
        t = r.say("%s means %s" % (term, means))
        r.file("define", {"definitions": [{"term": term, "means": means, "turn": t}]})
    left = sorted({w for q in r.st["questions"] for w in C.undefined(r.st, q)})
    if left:
        r.plain(*left)
    pr = premises or {}
    r.file("grill", {q: g(pr.get(q, ())) for q in r.st["questions"] if q != "Q1"})
    ids = sorted((q for q in r.st["questions"] if q != "Q1"), key=C.qkey)
    for i, a in enumerate(ids[:-1]):
        r.file("pairs", {"from": a, "to": {b: {"rel": "none", "why": "they ask for different "
                                                "things entirely"} for b in ids[i + 1:]}})


def answer(r, q, text, level="measured"):
    r.file("answer", {"id": q, "text": text, "level": level, "rests_on": ["C1"]})


def none(r, a, *skip):
    ev = r.ev
    gap = [b for q, bs in ev["todo"] if q == a for b in bs if b not in skip]
    if gap:
        r.file("effects", {"from": a, "to": {b: {"rel": "none", "why": "it does not touch that "
                                                  "at all"} for b in gap}})


def kill(rel, because, hits, why="the answer takes away its point"):
    return {"rel": rel, "why": why, "because": because, "hits": hits,
            "still_matters_if": "the count had been wrong for small accounts"}
