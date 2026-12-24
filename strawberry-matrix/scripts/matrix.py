#!/usr/bin/env python3
"""Strawberry matrix: hard gates on questions, and on what answers do to them.

    matrix.py new "the question, in the person's own words"
    matrix.py next            what to do now, and who does it
    matrix.py may Q3          exit 0 only if Q3 may be researched
    matrix.py check --final   exit 0 only if a report may be written
    matrix.py show            write matrix.html

Exit codes: 0 done or open, 2 FIX (bad input), 3 STOP (a gate is closed),
4 the whole project is halted.
"""
import argparse
import contextlib
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sm_core as C  # noqa: E402

HOME = "question-matrix"
ROLES = ("orchestrator", "griller", "researcher", "skeptic", "synthesizer")


class Fix(Exception):
    pass


class Stop(Exception):
    pass


# -------------------------------------------------------------------- storage

def folder(a, need=True):
    if a.dir:
        return a.dir
    p = os.path.join(HOME, "current")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return os.path.join(HOME, f.read().strip())
    if need:
        raise Fix("no project here. Start one: matrix.py new \"the question\"")


def load(a):
    p = os.path.join(folder(a), "state.json")
    if not os.path.exists(p):
        raise Fix("%s is missing" % p)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def write(path, text):
    d = os.path.dirname(path) or "."
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def save(a, st, what):
    d = folder(a)
    st["log"].append({"rev": st["rev"], "did": what})
    write(os.path.join(d, "state.json"), json.dumps(st, indent=1, ensure_ascii=False) + "\n")


@contextlib.contextmanager
def lock(a):
    """One writer at a time, so parallel workers cannot lose each other's work."""
    try:
        import fcntl
    except ImportError:
        yield
        return
    with open(os.path.join(folder(a), ".lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def bump(st):
    st["rev"] += 1
    return st["rev"]


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            x = json.load(f)
    except OSError as e:
        raise Fix("cannot read %s: %s" % (path, e.strerror))
    except ValueError as e:
        raise Fix("%s is not valid JSON: %s" % (path, e))
    if not isinstance(x, dict):
        raise Fix("%s must hold one JSON object" % path)
    return x


# ------------------------------------------------------------------- checking

def text(x, where, least=1):
    if not isinstance(x, str) or len(C.words(x)) < least:
        raise Fix("%s needs a sentence of at least %d word%s"
                  % (where, least, "" if least == 1 else "s"))
    return x.strip()


def quest(st, q):
    if q not in st["questions"]:
        raise Fix("there is no question %s. Known: %s"
                  % (q, ", ".join(sorted(st["questions"], key=C.qkey))))
    return st["questions"][q]


def turn(st, t, after, why):
    if not t:
        raise Fix("%s needs the person's own words. Ask, record the reply with "
                  "`matrix.py say \"...\"`, and give its number as the turn" % why)
    if t not in st["turns"]:
        raise Fix("there is no turn %s" % t)
    if st["turns"][t]["rev"] <= after:
        raise Stop("%s was said before the thing it is meant to settle. Ask again" % t)
    return st["turns"][t]


def voiced(st, wording, t, what):
    """The person said it, or was offered it and then agreed. Never the model alone."""
    tr = turn(st, t, 0, what)
    if C.norm(wording).rstrip(".") in C.norm(tr["text"]):
        return
    o = st["offers"].get(C.norm(wording))
    if o is None:
        raise Stop("%s: these words are not in %s. Use the person's own words, or `offer` "
                   "the wording, ask, and cite the reply" % (what, t))
    if tr["rev"] <= o:
        raise Stop("%s came before the wording was offered. Ask, and cite the reply" % t)
    if re.match(r"\s*(no|nope|not|don't|wrong|\u0644\u0627)\b", tr["text"], re.I):
        raise Stop("%s reads as a refusal: \"%s\"" % (t, tr["text"]))


def running(ev):
    if ev["project"]:
        raise Halt(ev)


class Halt(Stop):
    def __init__(self, ev):
        super().__init__("PROJECT HALTED. " + ev["project"])


def latest(st, names):
    r = max([st["questions"][q]["rev"] for q in names if q in st["questions"]] or [0])
    for k, c in list(st["effects"].items()) + list(st["pairs"].items()):
        if set(re.split(r"[>|]", k)) <= set(names):
            r = max(r, c["rev"])
    return r


# ------------------------------------------------------------------- commands

def cmd_new(a):
    # Only here: the rules never change in the middle of a project.
    import update
    if not os.environ.get("STRAWBERRY_UPDATED") and update.at_start():
        os.environ["STRAWBERRY_UPDATED"] = "1"
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
    slug = "-".join(w.lower() for w in C.words(a.question)[:6]) or "question"
    base, n = slug, 2
    while a.dir is None and os.path.exists(os.path.join(HOME, slug)):
        slug, n = "%s-%d" % (base, n), n + 1
    if a.dir is None:
        write(os.path.join(HOME, "current"), slug + "\n")
    elif os.path.exists(os.path.join(a.dir, "state.json")):
        raise Fix("%s already holds a project" % a.dir)
    os.makedirs(os.path.join(folder(a), "inbox"), exist_ok=True)
    st = {"version": 1, "rev": 1, "turns": {"T1": {"text": a.question, "rev": 0}},
          "questions": {"Q1": {"text": text(a.question, "the question"), "parent": None,
                               "why": "the main question", "rev": 1, "history": []}},
          "definitions": [], "plain": [], "offers": {}, "pairs": {}, "effects": {},
          "decisions": [], "stopped": None, "notice": a.notice, "log": []}
    save(a, st, "opened")
    if not os.environ.get("STRAWBERRY_NO_UPDATE"):
        update.opened(folder(a))
    print("Opened %s\n" % folder(a))
    cmd_next(a)


def cmd_say(a):
    st = load(a)
    t = "T%d" % (len(st["turns"]) + 1)
    st["turns"][t] = {"text": text(a.text, "the reply"), "rev": bump(st)}
    save(a, st, "recorded " + t)
    print("Recorded %s" % t)


def cmd_offer(a):
    st = load(a)
    if len(st["turns"]) < 2:
        raise Stop("ask first. A wording may be offered only after the person has tried")
    st["offers"][C.norm(a.text)] = bump(st)
    save(a, st, "offered a wording")
    print("Offered. Ask the person whether that is what they mean, and record the reply.")


def cmd_define(a):
    st, x = load(a), read(a.file)
    for i, d in enumerate(x.get("definitions") or []):
        w = "definitions[%d]" % i
        term = text(d.get("term"), w + ".term")
        means = text(d.get("means"), w + ".means", 3)
        key = " ".join(C.stem(v) for v in C.words(term))
        if (" %s " % key) in " " + " ".join(C.stem(v) for v in C.words(means)) + " ":
            raise Fix('%s: "%s" is defined by itself' % (w, term))
        soft = [v for v in C.words(means) if v.lower() in C.VAGUE]
        if soft:
            raise Fix('%s: "%s" is as open as the word it explains. Ask what would count'
                      % (w, '", "'.join(soft)))
        for q in d.get("for") or []:
            quest(st, q)
        voiced(st, means, d.get("turn"), 'the meaning of "%s"' % term)
        st["definitions"] = [o for o in st["definitions"] if not (
            C.norm(o["term"]) == C.norm(term) and o["for"] == (d.get("for") or []))]
        st["definitions"].append({"term": term, "means": means, "for": d.get("for") or [],
                                  "turn": d["turn"], "rev": bump(st)})
    p = x.get("plain")
    if p:
        ws = [text(w, "plain.words") for w in p.get("words") or []]
        soft = [w for w in ws if w.lower() in C.VAGUE]
        if soft:
            raise Fix('"%s" cannot be waved through as plain. Ask what it means here'
                      % '", "'.join(soft))
        tr = turn(st, p.get("turn"), 0, "calling words plain")
        lost = [w for w in ws if C.stem(w) not in [C.stem(v) for v in C.words(tr["text"])]
                and C.norm(", ".join(ws)) not in st["offers"]]
        if lost:
            raise Stop('%s does not mention "%s". `offer` the list "%s", ask, and cite the '
                       'reply' % (p["turn"], '", "'.join(lost), ", ".join(ws)))
        if C.norm(", ".join(ws)) in st["offers"]:
            voiced(st, ", ".join(ws), p["turn"], "calling words plain")
        st["plain"] = sorted(set(st["plain"]) | {w.lower() for w in ws})
        bump(st)
    if not (x.get("definitions") or p):
        raise Fix('the file needs "definitions" or "plain"')
    save(a, st, "settled words")
    done(a, st)


def cmd_grill(a):
    st, x = load(a), read(a.file)
    ev = C.evaluate(st)
    for q, g in x.items():
        old = quest(st, q).get("grill")
        block = [i for i in ev["issues"] if q in i["halts"] and i["kind"] in
                 ("definition", "convolution")]
        if block:
            raise Stop("%s cannot be grilled before its wording is settled: %s"
                       % (q, block[0]["text"]))
        text(g.get("objection"), q + ".objection (the best case that this question "
             "makes no sense)", 5)
        ps = g.get("premises")
        if not isinstance(ps, list):
            raise Fix("%s.premises must list what the question takes for granted" % q)
        if not ps:
            text(g.get("no_premises_because"), q + ".no_premises_because", 5)
            if C.LOADED.search(st["questions"][q]["text"]):
                raise Fix("%s starts from something being so. Name it in premises" % q)
        prior = {}
        if old:
            prior = {C.norm(p["text"]): p["result"] for p in old["premises"]}
            prior.update({k: old[k]["result"] for k in ("category", "answerable")})
        items = [("premises[%d]" % i, p) for i, p in enumerate(ps)]
        for k in ("category", "answerable"):
            if not isinstance(g.get(k), dict):
                raise Fix("%s.%s is missing" % (q, k))
            items.append((k, g[k]))
        for name, p in items:
            w = "%s.%s" % (q, name)
            if p.get("result") not in ("holds", "fails", "unclear"):
                raise Fix("%s.result must be holds, fails or unclear" % w)
            text(p.get("why"), w + ".why", 4)
            if name.startswith("premises"):
                text(p.get("text"), w + ".text", 3)
                was = prior.get(C.norm(p["text"]))
            else:
                was = prior.get(name)
            if was in ("unclear", "fails") and p["result"] == "holds" and \
                    old["print"] == C.q_print(st, q):
                turn(st, p.get("turn"), old["rev"], "%s was %s; clearing it" % (w, was))
        if old and old["print"] == C.q_print(st, q):
            gone = [t for t, r in prior.items() if r != "holds" and
                    t not in ("category", "answerable") and
                    t not in [C.norm(p["text"]) for p in ps]]
            if gone:
                raise Stop('%s: the doubt "%s" disappeared without being settled'
                           % (q, gone[0]))
        ans = g["answerable"].get("answers") or []
        if g["answerable"]["result"] == "holds" and len({C.norm(str(v)) for v in ans}) < 2:
            raise Fix("%s.answerable.answers needs two different answers it could have. "
                      "If only one is possible, it is not a question" % q)
        r = bump(st)
        st["questions"][q]["grill"] = {
            "print": C.q_print(st, q), "rev": r, "objection": g["objection"],
            "premises": [{k: p[k] for k in ("text", "result", "why")} for p in ps],
            "category": {k: g["category"][k] for k in ("result", "why")},
            "answerable": {"result": g["answerable"]["result"],
                           "why": g["answerable"]["why"], "answers": ans}}
        st["questions"][q]["rev"] = r
    save(a, st, "grilled " + ", ".join(x))
    done(a, st)


def cmd_add(a):
    st, x = load(a), read(a.file)
    ev = C.evaluate(st)
    running(ev)
    if ev["grilled"]["Q1"] != "stands":
        raise Stop("the main question must stand before it is split")
    qs = x.get("questions") or []
    if not qs:
        raise Fix('the file needs "questions"')
    for i, n in enumerate(qs):
        t = text(n.get("text"), "questions[%d].text" % i, 3)
        parent = n.get("parent") or "Q1"
        quest(st, parent)
        if parent in ev["out"]:
            raise Stop("%s has fallen; nothing can be asked under it" % parent)
        if C.norm(t) in [C.norm(o["text"]) for o in st["questions"].values()]:
            raise Fix("already asked: %s" % t)
        q = "Q%d" % (max(map(C.qkey, st["questions"])) + 1)
        st["questions"][q] = {"text": t, "parent": parent, "rev": bump(st), "history": [],
                              "why": text(n.get("why"), "questions[%d].why" % i, 3)}
        print("%s  %s" % (q, t))
    save(a, st, "added questions")
    done(a, st)


def cmd_pairs(a):
    st, x = load(a), read(a.file)
    ev = C.evaluate(st)
    running(ev)
    p, to = x.get("from"), x.get("to")
    quest(st, p)
    if not isinstance(to, dict) or not to:
        raise Fix('"to" must name each question compared with %s' % p)
    for q, c in to.items():
        quest(st, q)
        w = "to.%s" % q
        if q == p:
            raise Fix("%s cannot be compared with itself" % q)
        if st["questions"][q]["parent"] == p or st["questions"][p]["parent"] == q:
            raise Fix("%s and %s are parent and part already; leave the pair out" % (p, q))
        if c.get("rel") not in C.PAIR:
            raise Fix("%s.rel must be one of: %s" % (w, ", ".join(C.PAIR)))
        rel, key = c["rel"], C.pkey(p, q)
        if key.split("|")[0] != p:
            rel = {"needs": "needed_by", "needed_by": "needs"}.get(rel, rel)
        touch = C.related(dict(st, pairs={}), p, q)
        if rel != "none" or touch:
            if not c.get("why") and rel == "none":
                raise Fix("%s: %s, so \"none\" needs a why" % (w, touch))
            text(c.get("why"), w + ".why", 4)
        st["pairs"][key] = {"rel": rel, "why": c.get("why") or "", "rev": bump(st),
                            "print": C.pair_print(st, *key.split("|"))}
    save(a, st, "compared %s" % p)
    done(a, st)


def cmd_answer(a):
    st, x = load(a), read(a.file)
    q = x.get("id")
    quest(st, q)
    ev = C.evaluate(st)
    running(ev)
    if ev["status"][q] != "ready":
        raise Stop("%s is %s, not ready. %s" % (q, ev["status"][q], reason(ev, q)))
    if x.get("level") not in C.LEVELS:
        raise Fix("level must be one of: " + ", ".join(C.LEVELS))
    rests = x.get("rests_on") or []
    if x["level"] != "unresolved" and not rests:
        raise Fix("rests_on must name what the answer rests on (claim, source or data ids)")
    r = bump(st)
    st["questions"][q]["answer"] = {"text": text(x.get("text"), "text", 4), "rev": r,
                                    "level": x["level"], "rests_on": rests}
    st["questions"][q]["rev"] = r
    save(a, st, "answered " + q)
    done(a, st)


def cmd_effects(a):
    st, x = load(a), read(a.file)
    p, to = x.get("from"), x.get("to")
    A = quest(st, p).get("answer")
    if not A:
        raise Stop("%s has no answer yet, so it cannot change anything" % p)
    if not isinstance(to, dict) or not to:
        raise Fix('"to" must name each question the answer is checked against')
    for q, c in to.items():
        B, w = quest(st, q), "to.%s" % q
        rel = c.get("rel")
        if q == p:
            raise Fix("%s cannot act on itself" % q)
        if rel not in C.EFFECT:
            raise Fix("%s.rel must be one of: %s" % (w, ", ".join(C.EFFECT)))
        if rel in ("supports", "contradicts") and not B.get("answer"):
            raise Fix("%s has no answer yet, so %s cannot %s it. Use informs, reframes, "
                      "answers, irrelevant or nonsensical" % (q, p, rel.rstrip("s")))
        if q == "Q1" and rel == "answers":
            raise Fix("no part answers the main question alone. Use informs, then answer Q1")
        if A["level"] == "unresolved" and rel not in ("none", "informs"):
            raise Stop("%s is unresolved. An open answer cannot settle, sink or reword %s"
                       % (p, q))
        cell = {"rel": rel, "why": c.get("why") or ""}
        if rel == "none":
            touch = C.related(st, p, q)
            if touch and len(C.words(cell["why"])) < 4:
                raise Fix("%s: %s, so \"none\" needs a why" % (w, touch))
        else:
            cell["why"] = text(c.get("why"), w + ".why", 4)
            cell["because"] = text(c.get("because"), w + ".because", 2)
            if C.norm(cell["because"]) not in C.norm(A["text"]):
                raise Fix("%s.because must be copied word for word from the answer to %s"
                          % (w, p))
        if rel in ("supports", "contradicts"):
            pool = [B["answer"]["text"]]
        else:
            pool = [B["text"]] + C.premises(st, q)
        if rel not in ("none", "informs", "answers"):
            cell["hits"] = text(c.get("hits"), w + ".hits", 1)
            if not any(C.norm(cell["hits"]) in C.norm(v) for v in pool):
                raise Fix("%s.hits must be copied word for word from %s"
                          % (w, "the answer to " + q if len(pool) == 1 and B.get("answer")
                             and rel in ("supports", "contradicts")
                             else "%s or from what it takes for granted" % q))
        if rel in C.KILLS:
            cell["still_matters_if"] = text(c.get("still_matters_if"), w +
                ".still_matters_if (the best case that %s should live)" % q, 4)
        cell["print"], cell["rev"] = C.effect_print(st, p, q, rel), bump(st)
        st["effects"]["%s>%s" % (p, q)] = cell
    save(a, st, "checked the answer to %s" % p)
    ev = C.evaluate(st)
    for q in to:
        if q in ev["out"]:
            print("OUT  %s is %s. %s" % (q, ev["out"][q], ev["why"][q]))
    done(a, st)


def cmd_reword(a):
    st = load(a)
    B = quest(st, a.id)
    turn(st, a.turn, B["rev"], "rewording " + a.id)
    voiced(st, text(a.text, "the wording", 3), a.turn, "the new wording of " + a.id)
    B["history"].append({k: B[k] for k in ("text", "grill", "answer") if B.get(k)})
    B.pop("grill", None)
    B.pop("answer", None)
    B["text"], B["rev"] = a.text.strip(), bump(st)
    save(a, st, "reworded " + a.id)
    done(a, st)


def cmd_withdraw(a):
    st = load(a)
    B = quest(st, a.id)
    if not B.get("answer"):
        raise Fix("%s has no answer to withdraw" % a.id)
    B["history"].append({"answer": B.pop("answer"), "why": text(a.why, "--why", 3)})
    B["rev"] = bump(st)
    save(a, st, "withdrew the answer to " + a.id)
    done(a, st)


def cmd_decide(a):
    st = load(a)
    ev = C.evaluate(st)
    if a.key == "project":
        if a.choice not in ("stop", "resume"):
            raise Fix("for the project, choose stop or resume")
        tr = turn(st, a.turn, (st["stopped"] or {}).get("rev", 0), "that decision")
        st["stopped"] = {"why": tr["text"], "rev": bump(st)} if a.choice == "stop" else None
        save(a, st, a.choice + " the project")
        return done(a, st)
    if a.key in st["questions"]:
        if a.choice != "drop":
            raise Fix("for a question, the only choice is drop. For a doubt, give its key")
        if a.key == "Q1":
            raise Fix("to end the project: decide project stop --turn T#")
        sig, names, key = C.q_print(st, a.key), [a.key], "drop-" + a.key
    else:
        hit = [i for i in ev["issues"] if i["key"] == a.key]
        if hit:
            sig, opts = hit[0]["sig"], hit[0]["options"]
        elif a.key in ev["standing"]:
            sig, opts = ev["standing"][a.key], ["keep"]
        else:
            raise Fix("nothing called %s is open" % a.key)
        if a.choice not in opts or a.choice in ("reword", "drop"):
            how = [o for o in opts if o not in ("reword", "drop")]
            raise Stop("%s cannot be settled with \"%s\". %s" % (a.key, a.choice, " ".join(
                (["Allowed: %s." % ", ".join(how)] if how else []) +
                (["Reword: matrix.py reword Q# \"...\" --turn T#."] if "reword" in opts else []) +
                (["Drop: matrix.py decide Q# drop --turn T#."] if "drop" in opts else []))))
        names, key = re.findall(r"Q\d+", a.key) or (hit[0]["halts"] if hit else []), a.key
    tr = turn(st, a.turn, latest(st, names), "that decision")
    st["decisions"] = [d for d in st["decisions"] if d["key"] != key]
    st["decisions"].append({"key": key, "sig": sig, "choice": a.choice, "turn": a.turn,
                            "why": tr["text"], "rev": bump(st)})
    save(a, st, "decided %s: %s" % (key, a.choice))
    done(a, st)


# --------------------------------------------------------------------- output

def reason(ev, q):
    r = [i["text"] for i in ev["issues"] if q in i["halts"]]
    return "; ".join(r) or ev["why"].get(q) or {
        "ungrilled": "Grill it first",
        "uncompared": "Compare it with the other questions first",
        "unjudged": "An answer is out whose effect on it has not been judged",
        "settled": "It has an answer; withdraw that first"}.get(ev["status"][q], "")


def roles(a):
    for p in (os.path.join(folder(a), "roles.json"), "roles.json"):
        if os.path.exists(p):
            x = read(p)
            bad = [r for r in x if r not in ROLES]
            if bad:
                raise Fix("%s names an unknown role: %s. Roles: %s"
                          % (p, ", ".join(bad), ", ".join(ROLES)))
            return x
    return {}


def done(a, st):
    print("Saved.\n")
    page(a, st)
    cmd_next(a)


def page(a, st):
    import sm_page
    p = os.path.join(folder(a), "matrix.html")
    write(p, sm_page.render(st, C.evaluate(st)))
    return p


def cmd_show(a):
    print("Wrote %s" % page(a, load(a)))


def ask(issues):
    for i in issues:
        print("  [%s] %s" % (i["key"], i["text"]))
        print("    ASK, word for word: %s" % i["ask"])
        if i["options"]:
            print("    Then: %s" % ", ".join(i["options"]))


def cmd_next(a):
    st = load(a)
    ev, me = C.evaluate(st), roles(a)

    def head(role, what):
        who = me.get(role)
        print("%s  [%s%s]" % (what, role, ": " + who if who else ""))

    if ev["project"]:
        print("PROJECT HALTED. %s\n" % ev["project"])
        if ev["issues"]:
            head("orchestrator", "ASK THE PERSON. Do not answer for them, do not carry on.")
            ask(ev["issues"])
        elif not st["stopped"]:
            head("orchestrator", "ASK THE PERSON: should the main question be reworded, or "
                 "does the project end here?")
        print("\nRecord the reply: matrix.py say \"...\"")
        return
    if ev["todo"]:
        head("skeptic", "JUDGE what each new answer does to every other question. Nothing "
             "it could touch may be researched until then.")
        for q, gap in ev["todo"]:
            print("  %s: \"%s\"\n    against %s" % (q, st["questions"][q]["answer"]["text"],
                                                  ", ".join(gap)))
        print("  Write one file for each (references/records.md, \"effects\"), then: "
              "matrix.py effects FILE")
    if ev["issues"]:
        print()
        head("orchestrator", "ASK THE PERSON. These are halted; the rest may go on.")
        ask(ev["issues"])
    if ev["todo"]:
        return
    s = ev["status"]
    un = [q for q in ev["ids"] if s[q] == "ungrilled"]
    if un:
        print()
        head("griller", "GRILL %s (records.md, \"grill\"), then: matrix.py grill FILE"
             % ", ".join(un))
        for q in un:
            print("  %s  %s" % (q, st["questions"][q]["text"]))
        return
    gaps = [p for p in ev["missing_pairs"] if "halted" not in (s[p[0]], s[p[1]])]
    if gaps:
        print()
        head("skeptic", "COMPARE these pairs (records.md, \"pairs\"), then: matrix.py pairs "
             "FILE")
        print("  " + "  ".join("%s-%s" % p for p in gaps))
        return
    ready = [q for q in ev["ids"] if s[q] == "ready"]
    if len(ev["ids"]) == 1 and ready:
        print()
        head("orchestrator", "SPLIT the main question into parts that each ask one thing "
             "(records.md, \"questions\"), then: matrix.py add FILE")
        print("  If it needs no parts, answer Q1 directly: matrix.py answer FILE")
        return
    if ready:
        print()
        last = ready == ["Q1"]
        head("synthesizer" if last else "researcher",
             "ANSWER Q1 from the parts that stand" if last else
             "RESEARCH these. They can run in parallel, but record answers one at a time.")
        for q in ready:
            print("  %s  %s" % (q, st["questions"][q]["text"]))
        print("  Before each: matrix.py may Q#. After each: matrix.py answer FILE")
        return
    if not C.closed(ev):
        print("DONE. Every gate is open. The report may be written from the questions that "
              "stand:\n  matrix.py check --final && matrix.py show")


def cmd_status(a):
    st = load(a)
    ev = C.evaluate(st)
    if ev["project"]:
        print("PROJECT HALTED. %s" % ev["project"])
    for q in ev["ids"]:
        b = ev["by"].get(q)
        print("%-4s %-12s %s%s" % (q, ev["status"][q], st["questions"][q]["text"],
              "\n       by %s: %s" % (", ".join(b), ev["why"][q]) if b else ""))


def cmd_may(a):
    st = load(a)
    quest(st, a.id)
    ev = C.evaluate(st)
    running(ev)
    if ev["status"][a.id] != "ready":
        raise Stop("%s is %s. %s" % (a.id, ev["status"][a.id], reason(ev, a.id)))
    print("OPEN  %s may be researched" % a.id)


def cmd_check(a):
    st = load(a)
    ev = C.evaluate(st)
    left = C.closed(ev) if a.final else (
        ([ev["project"]] if ev["project"] else []) + [i["text"] for i in ev["issues"]])
    if ev["project"]:
        raise Halt(ev)
    if left:
        raise Stop("%d thing%s left:\n  - %s" % (len(left), "" if len(left) == 1 else "s",
                                               "\n  - ".join(left)))
    print("OPEN  every gate is open" if a.final else "OPEN  nothing is halted")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dir", help="project folder (default: the current one)")
    s = p.add_subparsers(dest="cmd", required=True)

    def sub(name, fn, *args, **kw):
        c = s.add_parser(name, help=kw.get("help"))
        for x in args:
            c.add_argument(x[0], **(x[1] if len(x) > 1 else {}))
        c.set_defaults(fn=fn, writes=kw.get("writes", True))
    T = ("--turn", {"help": "the turn holding the person's own words"})
    sub("new", cmd_new, ("question",),
        ("--notice", {"help": "a line shown on the page, such as \"Invented data\""}), writes=False, help="open a project")
    sub("next", cmd_next, writes=False, help="what to do now")
    sub("say", cmd_say, ("text",), help="record the person's words")
    sub("offer", cmd_offer, ("text",), help="propose a wording to the person")
    sub("define", cmd_define, ("file",), help="settle words")
    sub("grill", cmd_grill, ("file",), help="question the questions")
    sub("add", cmd_add, ("file",), help="add parts of the question")
    sub("pairs", cmd_pairs, ("file",), help="compare questions")
    sub("answer", cmd_answer, ("file",), help="record an answer")
    sub("effects", cmd_effects, ("file",), help="what an answer does to the rest")
    sub("reword", cmd_reword, ("id",), ("text",), T, help="change a question")
    sub("withdraw", cmd_withdraw, ("id",), ("--why", {"required": True}),
        help="take an answer back")
    sub("decide", cmd_decide, ("key",), ("choice",), T, help="record a human decision")
    sub("may", cmd_may, ("id",), writes=False, help="may this be researched?")
    sub("status", cmd_status, writes=False, help="one line for each question")
    sub("check", cmd_check, ("--final", {"action": "store_true"}), writes=False,
        help="is any gate closed?")
    sub("show", cmd_show, writes=False, help="write matrix.html")
    a = p.parse_args(argv)
    try:
        if a.writes:
            with lock(a):
                a.fn(a)
        else:
            a.fn(a)
    except Fix as e:
        print("FIX  %s" % e, file=sys.stderr)
        return 2
    except Halt as e:
        print("STOP  %s" % e, file=sys.stderr)
        return 4
    except Stop as e:
        print("STOP  %s" % e, file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
