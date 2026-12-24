"""Strawberry matrix, the part that decides.

It holds no opinions about the subject. It reads the records and works out,
the same way every time, which questions stand, which fell and why, and which
gate is closed. Python 3.9+, standard library only, no network.
"""
import hashlib
import json
import re

LEVELS = ("measured", "reported", "inferred", "unresolved")

# How two questions relate, judged before research. One entry per pair.
PAIR = {
    "none": "no bearing on each other",
    "needs": "the first cannot be answered until the second is",
    "needed_by": "the second cannot be answered until the first is",
    "same": "the same question in other words",
    "overlaps": "tangled: part of one is asked again inside the other",
    "conflicts": "they cannot both make sense as worded",
}
# What an answer does to another question, judged after the answer is out.
EFFECT = {
    "none": "changes nothing",
    "informs": "useful to it, but it still has to be asked",
    "supports": "agrees with its answer",
    "contradicts": "its answer cannot also be right",
    "answers": "already answers it",
    "irrelevant": "makes it no longer matter",
    "nonsensical": "removes something it takes for granted",
    "reframes": "it must be reworded before it can be asked",
}
KILLS = ("answers", "irrelevant", "nonsensical")
OUT = ("nonsensical", "irrelevant", "answered", "dropped", "orphaned")

STOP = set("""a an the and or nor but if then than that this these those there here
of in on at by for from to into onto over under with without within between among
across per as is are was were be been being am do does did doing done has have had
having can could may might must shall should will would not no any some all both
each every either neither such same other another own its it he she they them their
his her him we us our you your i me my mine who whom whose which what when where
why how whether while during before after about against through because so too very
just only also more most less least much many few up down out off again further once
s t vs versus et al""".split())
VAGUE = set("""good bad better best worse worst effective efficient successful success
significant significantly important meaningful substantial considerable strong weak
high low large small big long short fast slow optimal ideal appropriate proper
normal typical usual common popular often rarely sometimes frequently usually
recent modern easy hard difficult quality impact effect influence performance
improve improves improved improvement enhance affect affects affected work works
engaging viral natural real realistic healthy safe""".split())
POINTERS = re.compile(r"\b(it|its|this|that one|these|those|they|them|their|such|"
                      r"the (?:former|latter|above|same))\b", re.I)
DETERMINER_OK = re.compile(r"\b(?:it is|is it) (?=(?:true|possible|likely|worth|necessary|"
                           r"legal|rain\w*|snow\w*|the case)\b)|\bit takes?\b", re.I)
COMPARE = re.compile(r"\b(better|worse|more|less|fewer|higher|lower|greater|larger|"
                     r"smaller|faster|slower|stronger|weaker|longer|shorter)\b", re.I)
COMPARED = re.compile(r"\b(than|compared|relative to|versus|vs|between|"
                      r"the (?:more|less))\b", re.I)
LOADED = re.compile(r"^\W*(?:why|how (?:does|do|did|is|are|was|were|has|have)|"
                    r"what (?:causes?|caused|makes?|made|explains?|drives?|leads?)|"
                    r"when (?:did|does|do|will)|who (?:first|invented|caused)|"
                    r"which)\b", re.I)


def words(text):
    return re.findall(r"[^\W_]+(?:['\u2019-][^\W_]+)*", text or "")


def stem(w):
    w = w.lower().replace("\u2019", "'")
    w = re.sub(r"'s?$", "", w)
    if len(w) > 4:
        for a, b in (("ies", "y"), ("sses", "ss"), ("ing", ""), ("ed", ""),
                     ("es", "e"), ("s", "")):
            if w.endswith(a) and len(w) - len(a) >= 3 and not w.endswith("ss"):
                w = w[:-len(a)] + b
                break
    return w[:-1] if len(w) > 4 and w.endswith("e") else w


def norm(t):
    t = (t or "").replace("\u2019", "'").replace("\u2018", "'")
    t = t.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", t).strip().lower()


def content(text):
    """Every word that carries meaning, once, in order."""
    out = []
    for w in words(text):
        if w.lower() not in STOP and stem(w) not in [stem(x) for x in out]:
            out.append(w)
    return out


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()[:16]


def qkey(q):
    return int(q[1:])


# ---------------------------------------------------------------- definitions

def defs_for(st, q):
    """The definitions that apply to one question: its own first, else shared."""
    text = " " + " ".join(stem(w) for w in words(st["questions"][q]["text"])) + " "
    out = {}
    for d in st["definitions"]:
        key = " ".join(stem(w) for w in words(d["term"]))
        if (" %s " % key) not in text:
            continue
        if d["for"] and q not in d["for"]:
            continue
        if key not in out or d["for"]:
            out[key] = d
    return out


def undefined(st, q):
    covered = set()
    for key in defs_for(st, q):
        covered.update(key.split())
    plain = {stem(w) for w in st["plain"]}
    return [w for w in content(st["questions"][q]["text"])
            if stem(w) not in covered and stem(w) not in plain]


def circular(st):
    """Terms that are defined through each other, so neither says anything."""
    keys = {" ".join(stem(w) for w in words(d["term"])): d for d in st["definitions"]}
    graph = {}
    for k, d in keys.items():
        t = " " + " ".join(stem(w) for w in words(d["means"])) + " "
        graph[k] = [o for o in keys if o != k and (" %s " % o) in t]
    return [[keys[k]["term"] for k in c] for c in cycles(graph)]


def cycles(graph):
    """Groups that can reach themselves (strongly connected, size over one)."""
    reach = {}
    for a in graph:
        seen, todo = set(), list(graph[a])
        while todo:
            n = todo.pop()
            if n not in seen:
                seen.add(n)
                todo += graph.get(n, [])
        reach[a] = seen
    out, used = [], set()
    for a in sorted(graph):
        if a in reach[a] and a not in used:
            g = sorted(b for b in reach[a] if a in reach.get(b, ()))
            used.update(g)
            out.append(g)
    return out


def tangles(text):
    """Convolution: signs that a wording holds more, or less, than one question."""
    out = []
    t = text.strip()
    if len(re.findall("[?\u061f\uff1f]", t)) > 1:
        out.append(("several", "it holds more than one question mark"))
    if not t.endswith(("?", "\u061f", "\uff1f")):
        out.append(("shape", "it does not end as a question"))
    if re.search(r"\band/or\b", t, re.I):
        out.append(("several", '"and/or" asks at least two questions'))
    m = re.search(r"\b(?:and|or|but)\s+(?:if so\b|how|why|what|when|where|who|which|whether|"
                  r"does|do|did|is|are|was|were|can|could|will|would|should)\b", t, re.I)
    if m:
        out.append(("several", '"%s" starts a second question' % m.group(0)))
    elif re.search(r"\b(?:and|or)\b", re.sub(r"\bbetween\b[^,?]*?\band\b", "between", t,
                                            flags=re.I), re.I):
        out.append(("joined", "two things are joined by and/or; if they could have "
                              "different answers, they are two questions"))
    m = POINTERS.search(DETERMINER_OK.sub(" ", t))
    if m:
        out.append(("pointer", 'what does "%s" point at?'
                    % m.group(0)))
    m = COMPARE.search(t)
    if m and not COMPARED.search(t):
        out.append(("comparison", '"%s" than what?' % m.group(0)))
    if len(re.findall(r"\b(?:not|no|never|without|un\w{4,}less)\b|n't\b", t, re.I)) > 1:
        out.append(("negation", "more than one negation"))
    if len(words(t)) > 35:
        out.append(("long", "%d words; it probably hides a second question"
                    % len(words(t))))
    return out


# --------------------------------------------------------------- fingerprints

def q_print(st, q):
    x = st["questions"][q]
    return digest(x["text"], sorted((k, d["means"]) for k, d in defs_for(st, q).items()))


def premises(st, q):
    g = st["questions"][q].get("grill")
    return [p["text"] for p in g["premises"]] if g else []


def pair_print(st, a, b):
    return digest(q_print(st, a), q_print(st, b))


def ans_print(st, q):
    a = st["questions"][q].get("answer")
    return digest(a["text"], a["level"]) if a else None


def effect_print(st, a, b, rel):
    both = rel in ("supports", "contradicts")
    return digest(q_print(st, a), ans_print(st, a), q_print(st, b), premises(st, b),
                  ans_print(st, b) if both else None)


def pkey(a, b):
    return "%s|%s" % tuple(sorted((a, b), key=qkey))


def related(st, a, b):
    """Pairs where "none" needs a reason, because they visibly touch."""
    A, B = st["questions"][a], st["questions"][b]
    if A["parent"] == b or B["parent"] == a:
        return "one is a part of the other"
    c = st["pairs"].get(pkey(a, b))
    if c and c["rel"] != "none":
        return "you marked this pair \"%s\"" % c["rel"]
    root = {stem(w) for w in content(st["questions"]["Q1"]["text"])}
    share = ({stem(w) for w in content(A["text"])} &
             {stem(w) for w in content(B["text"])}) - root
    if share:
        w = [w for w in content(A["text"]) if stem(w) in share]
        return "both are about \"%s\"" % '", "'.join(w)
    return None


# ----------------------------------------------------------------- the verdict

def grill_verdict(g):
    """stands | nonsensical | unclear, from the checks. Never typed in."""
    marks = [p["result"] for p in g["premises"]] + [g["category"]["result"],
                                                    g["answerable"]["result"]]
    if "fails" in marks:
        return "nonsensical"
    return "unclear" if "unclear" in marks else "stands"


def evaluate(st):
    """The whole state of the project, worked out from the records alone."""
    Q = st["questions"]
    ids = sorted(Q, key=qkey)
    issues, status, why, out, by = [], {}, {}, {}, {}

    def decided(key, sig):
        for d in st["decisions"]:
            if d["key"] == key and d["sig"] == sig:
                return d["choice"]
        return None

    def issue(key, sig, halts, kind, text, ask, options):
        issues.append({"key": key, "sig": sig, "halts": sorted(set(halts), key=qkey),
                       "kind": kind, "text": text, "ask": ask, "options": options})

    # ---- words, wording, grill
    grilled = {}
    for q in ids:
        miss = undefined(st, q)
        if miss:
            issue("words-" + q, digest(miss), [q], "definition",
                  "%s uses words nobody has settled: %s" % (q, ", ".join(miss)),
                  "In \"%s\", what exactly do you mean by %s? What would count, and "
                  "what would not?" % (Q[q]["text"], ", ".join('"%s"' % w for w in miss)),
                  [])
        for kind, text in tangles(Q[q]["text"]):
            sig = digest(Q[q]["text"], kind)
            key = "%s-%s" % (kind, q)
            hard = kind in ("shape", "several")
            if decided(key, sig) == "keep":
                continue
            issue(key, sig, [q], "convolution", "%s is tangled: %s" % (q, text),
                  "\"%s\": %s. How should it be worded so that it asks one thing?"
                  % (Q[q]["text"], text), ["reword"] if hard else ["keep", "reword"])
        g = Q[q].get("grill")
        grilled[q] = None
        if g and g["print"] == q_print(st, q):
            grilled[q] = grill_verdict(g)
            if grilled[q] == "unclear":
                bad = ([p["text"] for p in g["premises"] if p["result"] == "unclear"] +
                       [g[k]["why"] for k in ("category", "answerable")
                        if g[k]["result"] == "unclear"])
                issue("unclear-" + q, digest(g["print"], bad), [q], "grill",
                      "%s cannot be judged yet: %s" % (q, "; ".join(bad)),
                      "\"%s\" rests on something unclear: %s. What do you hold to be "
                      "the case?" % (Q[q]["text"], "; ".join(bad)), ["reword"])
    for c in circular(st):
        halted = [q for q in ids if set(k for k in defs_for(st, q)) &
                  {" ".join(stem(w) for w in words(t)) for t in c}]
        issue("circular-words-" + "-".join(re.sub(r"\W+", "", t) for t in c), digest(c),
              halted or ["Q1"], "definition",
              "These are defined through each other: %s" % ", ".join(c),
              "You defined %s through each other, so none of them is pinned down. What "
              "does the first one mean without using the others?"
              % " and ".join('"%s"' % t for t in c), [])
    terms = {}
    for q in ids:
        for k, d in defs_for(st, q).items():
            terms.setdefault(k, {}).setdefault(norm(d["means"]), []).append((q, d))
    for k, m in sorted(terms.items()):
        if len(m) > 1:
            qs = [q for v in m.values() for q, _ in v]
            t = list(m.values())[0][0][1]["term"]
            sig = digest(sorted(m), sorted(qs))
            if decided("two-meanings-" + k.replace(" ", "-"), sig) != "keep":
                issue("two-meanings-" + k.replace(" ", "-"), sig, qs, "definition",
                      "\"%s\" means different things in %s" % (t, ", ".join(sorted(set(qs), key=qkey))),
                      "You use \"%s\" in %d senses: %s. Is that intended?"
                      % (t, len(m), " / ".join(v[0][1]["means"] for v in m.values())),
                      ["keep"])

    # ---- what falls: dropped by hand, by the grill, by an answer
    dropped = {}
    for d in st["decisions"]:
        if d["choice"] == "drop" and d["sig"] == q_print(st, d["key"][5:]):
            dropped[d["key"][5:]] = d
    for q in dropped:
        out[q], why[q] = "dropped", "You dropped it: %s" % dropped[q]["why"]
    fell = [q for q in ids if grilled[q] == "nonsensical"]
    for q in fell:
        g = Q[q]["grill"]
        bad = ([p for p in g["premises"] if p["result"] == "fails"] +
               [g[k] for k in ("category", "answerable") if g[k]["result"] == "fails"])
        out[q] = "nonsensical"
        why[q] = "; ".join("%s (%s)" % (p["text"], p["why"]) if "text" in p
                           else p["why"] for p in bad)
        by[q] = ["grill"]

    edges = {}
    for key, c in sorted(st["effects"].items()):
        a, b = key.split(">")
        if a not in Q or b not in Q or not Q[a].get("answer"):
            continue
        if c["print"] == effect_print(st, a, b, c["rel"]):
            edges[(a, b)] = c
    live, standing = {}, {}
    for (a, b), c in edges.items():
        if c["rel"] not in KILLS:
            continue
        key, sig = "effect-%s-%s" % (a, b), digest(c["print"], c["rel"])
        choice = decided(key, sig)
        if choice == "keep":
            continue
        if Q[a]["answer"]["level"] == "inferred" and choice != "accept":
            issue(key, sig, [b], "weak",
                  "%s would make %s %s, but %s is only inferred" % (a, b, c["rel"], a),
                  "%s was reasoned, not observed: \"%s\". It would make \"%s\" %s. Should "
                  "it?" % (a, Q[a]["answer"]["text"], Q[b]["text"], c["rel"]),
                  ["accept", "keep"])
            continue
        live[(a, b)] = c
        standing[key] = sig
    # An answer whose own question has no sense carries no force. Settle that first:
    # a question stands when everything that attacks it has fallen.
    att = {q: [a for (a, b), c in live.items() if b == q and c["rel"] == "nonsensical"]
           for q in ids}
    lab = {q: "OUT" for q in fell}
    changed = True
    while changed:
        changed = False
        for q in ids:
            if q in lab:
                continue
            if any(lab.get(a) == "IN" for a in att[q]):
                lab[q] = "OUT"
            elif all(lab.get(a) == "OUT" for a in att[q]):
                lab[q] = "IN"
            else:
                continue
            changed = True
    stuck = [q for q in ids if q not in lab]
    for q in ids:
        if lab.get(q) == "OUT" and q not in out:
            a = sorted((a for a in att[q] if lab.get(a) == "IN"), key=qkey)
            out[q], by[q], why[q] = "nonsensical", a, live[(a[0], q)]["why"]
    if stuck:
        issue("knot-" + "-".join(stuck), digest([live[e]["print"] for e in sorted(live)
              if e[0] in stuck and e[1] in stuck]), stuck, "knot",
              "%s undo each other, so none can be trusted" % ", ".join(stuck),
              "The answers to %s each remove what the others take for granted. Which one "
              "do you hold to?" % ", ".join(stuck), ["reword", "drop"])
    moot = {(a, b): c for (a, b), c in live.items()
            if c["rel"] in ("answers", "irrelevant") and lab.get(a) == "IN"
            and lab.get(b) == "IN"}
    knots = cycles({q: [b for (a, b) in moot if a == q] for q in ids})
    for g in knots:
        issue("knot-" + "-".join(g), digest([moot[e]["print"] for e in sorted(moot)
              if e[0] in g and e[1] in g]), g, "knot",
              "%s each make the other unnecessary" % " and ".join(g),
              "%s each make the other unnecessary. Which one do you want to keep?"
              % " and ".join("\"%s\"" % Q[q]["text"] for q in g), ["reword", "drop"])
    for (a, b), c in sorted(moot.items()):
        if any(a in g and b in g for g in knots):
            continue
        if b not in out:
            out[b] = "answered" if c["rel"] == "answers" else "irrelevant"
            by[b], why[b] = [a], c["why"]
        elif out[b] in ("answered", "irrelevant") and a not in by.get(b, []):
            by[b].append(a)
    changed = True
    while changed:
        changed = False
        for q in ids:
            p = Q[q]["parent"]
            if p and q not in out and p != "Q1" and p in out and out[p] != "answered":
                key, sig = "orphan-" + q, digest(p, out[p])
                if decided(key, sig) != "keep":
                    out[q], by[q] = "orphaned", [p]
                    standing[key] = sig
                    why[q] = "It only served %s, which is %s." % (p, out[p])
                    changed = True

    # ---- pairs
    needs, missing_pairs = {q: [] for q in ids}, []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if Q[b]["parent"] == a or Q[a]["parent"] == b:
                continue
            c = st["pairs"].get(pkey(a, b))
            if not c or c["print"] != pair_print(st, a, b):
                if a not in out and b not in out:
                    missing_pairs.append((a, b))
                continue
            if a in out or b in out:
                if c["rel"] == "needs":
                    needs[a].append(b)
                elif c["rel"] == "needed_by":
                    needs[b].append(a)
                continue
            if c["rel"] == "needs":
                needs[a].append(b)
            elif c["rel"] == "needed_by":
                needs[b].append(a)
            elif c["rel"] in ("same", "overlaps", "conflicts"):
                key = "%s-%s-%s" % (c["rel"], a, b)
                if c["rel"] == "overlaps" and decided(key, c["print"]) == "keep":
                    continue
                halts = [b] if c["rel"] == "same" else [a, b]
                issue(key, c["print"], [h for h in halts if h != "Q1"] or [b],
                      "convolution", "%s and %s: %s. %s" % (a, b, PAIR[c["rel"]], c["why"]),
                      "\"%s\" and \"%s\": %s. %s" % (Q[a]["text"], Q[b]["text"], c["why"], {
                          "same": "Which wording do you want to keep?",
                          "overlaps": "How should they be split so that each asks its own thing?",
                          "conflicts": "Which one is right, and how should the other change?",
                      }[c["rel"]]),
                      (["keep"] if c["rel"] == "overlaps" else []) + ["reword", "drop"])
    for g in cycles(needs):
        issue("circle-" + "-".join(g), digest(g, [q_print(st, q) for q in g]), g,
              "convolution", "%s wait for each other" % ", ".join(g),
              "%s each need the other answered first. Which can be asked on its own, and "
              "how?" % ", ".join(g), ["reword", "drop"])
    for q in ids:
        for n in needs[q]:
            if q in out or n not in out or out[n] == "answered":
                continue
            key, sig = "lost-%s-%s" % (q, n), digest(out[n], q_print(st, q), q_print(st, n))
            if decided(key, sig) == "keep":
                continue
            issue(key, sig, [q], "lost", "%s needs %s, which is %s" % (q, n, out[n]),
                  "\"%s\" was going to rest on \"%s\", which fell (%s). Does it still make "
                  "sense?" % (Q[q]["text"], Q[n]["text"], out[n]), ["keep", "reword", "drop"])

    # ---- effects of answers still to be judged, and what they ask for
    todo = []
    for a in ids:
        if not Q[a].get("answer") or lab.get(a) == "OUT" or a in dropped:
            continue
        gap = [b for b in ids if b != a and b not in out and (a, b) not in edges]
        if gap:
            todo.append((a, gap))
    for (a, b), c in sorted(edges.items()):
        if lab.get(a) != "IN" or a in dropped or b in out:
            continue
        if c["rel"] == "reframes":
            issue("reframe-%s-%s" % (a, b), c["print"], [b], "reframe",
                  "%s changes how %s must be asked: %s" % (a, b, c["why"]),
                  "Because \"%s\", the question \"%s\" no longer fits: %s. How do you want "
                  "to ask it now?" % (c["because"], Q[b]["text"], c["why"]), ["reword", "drop"])
        elif c["rel"] == "contradicts" and Q[b].get("answer"):
            x, y = sorted((a, b), key=qkey)
            key, sig = "clash-%s-%s" % (x, y), digest(ans_print(st, x), ans_print(st, y))
            if any(i["key"] == key for i in issues) or decided(key, sig) == "keep":
                continue
            issue(key, sig, [x, y], "clash", "The answers to %s and %s cannot both be right"
                  % (x, y), "\"%s\" and \"%s\" cannot both be right: %s. Research one again "
                  "(withdraw it), or report the clash as open (keep)?"
                  % (Q[x]["answer"]["text"], Q[y]["answer"]["text"], c["why"]), ["keep"])

    # ---- status of each question
    issues = [i for i in issues if i["kind"] == "knot" or
              any(h not in out for h in i["halts"])]
    halted = {}
    for i in issues:
        for q in i["halts"]:
            if q not in out:
                halted.setdefault(q, []).append(i["key"])
    pair_gap = {q for p in missing_pairs for q in p}
    unjudged = {b for _, g in todo for b in g}
    for q in ids:
        kids = [k for k in ids if k != q and (Q[k]["parent"] == q or
                (q == "Q1" and k != "Q1"))]
        waits = [n for n in needs[q] + kids if n not in out and
                 (not Q[n].get("answer") or n in halted)]
        if q in out:
            s = out[q]
        elif q in halted:
            s = "halted"
        elif Q[q].get("answer"):
            s = "settled"
        elif grilled[q] is None:
            s = "ungrilled"
        elif q in unjudged:
            s = "unjudged"
        elif q in pair_gap:
            s = "uncompared"
        elif waits:
            s = "waiting"
            why[q] = "Waits for %s" % ", ".join(sorted(set(waits), key=qkey))
        else:
            s = "ready"
        status[q] = s
    stop = st.get("stopped")
    project = None
    if stop:
        project = "You stopped the project: %s" % stop["why"]
    elif "Q1" in out:
        project = ("The main question fell (%s): %s" % (out["Q1"], why["Q1"]))
    elif "Q1" in halted:
        project = "The main question is itself in question: " + "; ".join(
            i["text"] for i in issues if "Q1" in i["halts"])
    elif issues and not todo and not any(s in ("ready", "ungrilled", "uncompared")
                                         for s in status.values()):
        project = "Every question still open waits for you."
    return {"ids": ids, "status": status, "why": why, "by": by, "out": out,
            "issues": issues, "project": project, "missing_pairs": missing_pairs,
            "todo": todo, "edges": edges, "needs": needs, "grilled": grilled,
            "standing": standing}


def closed(ev):
    """What still stands between this project and a finished report."""
    left = []
    if ev["project"]:
        left.append("Project halted. " + ev["project"])
    left += ["%s: %s" % (i["key"], i["text"]) for i in ev["issues"]]
    left += ["%s and %s have not been compared" % p for p in ev["missing_pairs"]]
    left += ["The answer to %s has not been checked against %s" % (a, ", ".join(g))
             for a, g in ev["todo"]]
    left += ["%s is %s" % (q, {"ready": "not answered yet", "waiting": "waiting",
             "ungrilled": "not grilled yet"}[s]) for q, s in ev["status"].items()
             if s in ("ready", "waiting", "ungrilled")]
    return left
