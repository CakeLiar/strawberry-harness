"""Draws the matrix as one self-contained page. Draws only what the records say."""
import html
import json

import sm_core as C

E = html.escape
MARK = {"none": ("\u00b7", "n"), "informs": ("i", "i"), "supports": ("+", "ok"),
        "contradicts": ("\u2260", "r"), "answers": ("\u2713", "k"),
        "irrelevant": ("\u2715", "k"), "nonsensical": ("\u2205", "r"),
        "reframes": ("~", "w"), "needs": ("\u2190", "i"), "needed_by": ("\u2192", "i"),
        "same": ("=", "w"), "overlaps": ("\u2229", "w"), "conflicts": ("\u2260", "r"),
        "part": ("\u2282", "n"), "gap": ("?", "g"), "off": ("", "x")}
STATE = {"nonsensical": "Makes no sense", "irrelevant": "No longer matters",
         "answered": "Already answered", "dropped": "Dropped", "orphaned": "Lost its purpose",
         "halted": "Halted, needs you", "settled": "Answered", "ungrilled": "Not grilled yet",
         "unjudged": "Waiting on the matrix", "uncompared": "Not compared yet",
         "waiting": "Waiting", "ready": "Ready to research"}

CSS = """
:root{--bg:#f4f5f3;--surface:#fff;--border:#dfe3e0;--bright:#888e8b;--text:#121614;--dim:#545e59;
--accent:#955700;--tint:rgba(149,87,0,.12);--ok:#1c7443;--warn:#7a5e00;--risk:#b0341e;--info:#1a6890;
--body:'Geist','Inter',system-ui,-apple-system,'Segoe UI',Arial,sans-serif;
--mono:'Geist Mono','SF Mono',ui-monospace,Menlo,Consolas,monospace}
@media(prefers-color-scheme:dark){:root{--bg:#0b0d0c;--surface:#121614;--border:#262d29;--bright:#5e6662;
--text:#e6ebe8;--dim:#919d97;--accent:#f2a93b;--tint:rgba(242,169,59,.14);--ok:#6fcf97;--warn:#e8c547;
--risk:#ef6f5c;--info:#6cb6e0}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:1rem/1.55 var(--body)}
main{max-width:76rem;margin:0 auto;padding:3rem 1.5rem 6rem}
h1{font-size:clamp(1.6rem,3.6vw,2.5rem);line-height:1.15;letter-spacing:-.02em;margin:0 0 1rem;max-width:24em;text-wrap:balance}
h2{font-size:1.3rem;margin:3rem 0 .75rem;letter-spacing:-.01em}p{margin:.4rem 0;max-width:68ch}
.dim{color:var(--dim)}button{font:inherit;color:inherit;background:none;border:0;cursor:pointer;text-align:left}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.halt{border:1px solid var(--risk);border-radius:10px;background:var(--surface);padding:1rem 1.25rem;margin:1.5rem 0}
.halt b{color:var(--risk)}.cols{display:grid;grid-template-columns:minmax(0,1fr) 21rem;gap:1.5rem;align-items:start}
.box{background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:auto}
table{border-collapse:collapse;width:100%}th,td{border:1px solid var(--border);padding:0;font-weight:400}
thead th{font-family:var(--mono);font-size:.85rem}thead button,td button{width:100%;min-width:2.75rem;height:2.75rem;text-align:center;font-family:var(--mono)}
tbody th{min-width:15rem;text-align:left}tbody th button{padding:.45rem .8rem;width:100%;line-height:1.35;font-size:.9rem}
tbody th small{display:block;color:var(--dim);font-size:.75rem}.id{font-family:var(--mono);color:var(--dim);margin-right:.4rem}
.out .t,.out-h{text-decoration:line-through;text-decoration-color:var(--risk);color:var(--dim)}
.c-n,.c-x{color:var(--dim)}.c-i{color:var(--info)}.c-ok{color:var(--ok)}.c-w{color:var(--warn)}.c-r{color:var(--risk)}
.c-k{color:var(--accent)}td .kill{background:var(--tint);font-weight:700}.c-r.kill{background:color-mix(in srgb,var(--risk) 14%,transparent)}
.c-g{color:var(--risk);font-weight:700}td.self{background:repeating-linear-gradient(135deg,var(--border) 0 1px,transparent 1px 6px)}
td.col-out{background:repeating-linear-gradient(135deg,var(--border) 0 1px,transparent 1px 9px)}
td button:hover,th button:hover{background:var(--tint)}[aria-pressed=true]{box-shadow:inset 0 0 0 2px var(--accent)}
aside{position:sticky;top:1rem;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:1.1rem 1.25rem;max-height:calc(100vh - 2rem);overflow:auto}
aside h3{margin:0 0 .5rem;font-size:1.05rem;line-height:1.3}aside dt{font-size:.78rem;color:var(--dim);margin-top:.75rem}aside dd{margin:.1rem 0 0;overflow-wrap:anywhere}
.legend{display:flex;flex-wrap:wrap;gap:.3rem 1.2rem;font-size:.85rem;color:var(--dim);margin:.75rem 0}.legend b{font-family:var(--mono);margin-right:.3rem}
.bar{display:flex;flex-wrap:wrap;gap:.75rem;align-items:center;margin:1rem 0 .5rem;font-size:.9rem}
.sw{border:1px solid var(--bright);border-radius:99px;padding:.25rem .8rem}
ol.f{list-style:none;padding:0;margin:0}ol.f button{display:block;width:100%;padding:.8rem 0;border-top:1px solid var(--border)}
ol.f s{color:var(--dim);text-decoration-color:var(--risk)}.hide .out,.hide .o{display:none}
@media(max-width:900px){.cols{grid-template-columns:minmax(0,1fr)}aside{position:static;max-height:none}tbody th{min-width:11rem}}
"""
JS = """
const D=JSON.parse(document.getElementById('d').textContent),P=document.getElementById('p');let on;
document.addEventListener('click',e=>{const b=e.target.closest('[data-k]');if(b){show(b);return}
const s=e.target.closest('#h');if(s){const h=document.body.classList.toggle('hide');s.setAttribute('aria-pressed',h);
s.textContent=(h?'Show ':'Hide ')+s.dataset.n}});
function show(b){const r=D[b.dataset.k];if(!r)return;if(on)on.removeAttribute('aria-pressed');on=b;b.setAttribute('aria-pressed','true');
P.replaceChildren();const h=document.createElement('h3');h.textContent=r.h;P.append(h);const l=document.createElement('dl');l.style.margin=0;
for(const [k,v] of r.f){const t=document.createElement('dt'),d=document.createElement('dd');t.textContent=k;d.textContent=v;l.append(t,d)}
P.append(l);if(innerWidth<=900)P.scrollIntoView({behavior:'smooth',block:'nearest'})}
"""


def cell(st, ev, a, b):
    """What sits at (a, b): the answer's effect if judged, else the wording's relation."""
    Q = st["questions"]
    e = ev["edges"].get((a, b))
    if e:
        f = [["What it does", C.EFFECT[e["rel"]]]]
        for k, n in (("why", "Why"), ("because", "Words in the answer to %s" % a),
                     ("hits", "What they touch in %s" % b),
                     ("still_matters_if", "%s would still matter if" % b)):
            if e.get(k):
                f.append([n, e[k]])
        f.append(["The answer to %s rests on" % a, "%s: %s" % (Q[a]["answer"]["level"],
                  ", ".join(map(str, Q[a]["answer"]["rests_on"])) or "nothing yet")])
        if e["rel"] in C.KILLS and a not in ev["by"].get(b, []):
            f.append(["Not in force", "Overruled, waiting for you, or %s has itself fallen." % a])
        return e["rel"], "Answer to %s \u2192 %s" % (a, b), f
    if any(q == a and b in g for q, g in ev["todo"]):
        return "gap", "Answer to %s \u2192 %s" % (a, b), [["Gate closed", "The answer is out, "
                "but nobody has judged what it does to %s." % b]]
    if Q[a]["parent"] == b or Q[b]["parent"] == a:
        kid, top = (a, b) if Q[a]["parent"] == b else (b, a)
        return "part", "%s and %s" % (a, b), [["Wording", "%s is a part of %s" % (kid, top)]]
    c = st["pairs"].get(C.pkey(a, b))
    if c and c["print"] == C.pair_print(st, *C.pkey(a, b).split("|")):
        rel = c["rel"]
        if C.qkey(a) > C.qkey(b):
            rel = {"needs": "needed_by", "needed_by": "needs"}.get(rel, rel)
        return rel, "%s and %s, as worded" % (a, b), [["Relation", C.PAIR[rel]]] + (
            [["Why", c["why"]]] if c["why"] else [])
    if a in ev["out"] or b in ev["out"]:
        return "off", "%s and %s" % (a, b), [["Not needed", "One of them has already fallen."]]
    return "gap", "%s and %s" % (a, b), [["Gate closed", "These two have not been compared."]]


def cap(t):
    return t[:1].upper() + t[1:]


def state(st, ev, q):
    a = st["questions"][q].get("answer")
    if ev["status"][q] == "settled" and a["level"] == "unresolved":
        return "Tried, still open"
    return STATE[ev["status"][q]]


def question(st, ev, q):
    x, f = st["questions"][q], []
    f.append(["State", state(st, ev, q)])
    if q in ev["why"]:
        by = [b for b in ev["by"].get(q, []) if b != "grill"]
        f.append(["Why" if not by else "Because of the answer to " + ", ".join(by)
                  if ev["status"][q] != "orphaned" else "Because of " + ", ".join(by),
                  ev["why"][q]])
    f += [["Halted by", "%s \u2014 %s" % (i["text"], i["ask"])] for i in ev["issues"]
          if q in i["halts"]]
    if x.get("answer"):
        f.append(["Answer (%s)" % x["answer"]["level"], x["answer"]["text"]])
    g = x.get("grill")
    if g:
        f += [["Takes for granted, %s" % p["result"], "%s. %s" % (p["text"].rstrip("."), p["why"])]
              for p in g["premises"]]
        f.append(["Best case that it makes no sense", g["objection"]])
    f += [['"%s" means' % d["term"], d["means"]] for d in C.defs_for(st, q).values()]
    f += [["Earlier wording", h["text"]] for h in x["history"] if h.get("text")]
    f += [["Withdrawn answer", h["answer"]["text"]] for h in x["history"] if h.get("answer")]
    return {"h": "%s  %s" % (q, x["text"]), "f": [[k, cap(v)] for k, v in f]}


def render(st, ev):
    Q, ids = st["questions"], ev["ids"]
    data, rows = {q: question(st, ev, q) for q in ids}, []
    used = set()
    for a in ids:
        o = a in ev["out"]
        r = ['<tr class="%s"><th scope="row"><button data-k="%s"><span class="id">%s</span>'
             '<span class="t">%s</span><small>%s</small></button></th>'
             % ("out" if o else "", a, a, E(Q[a]["text"]), E(state(st, ev, a)))]
        for b in ids:
            oc = " o" if b in ev["out"] else ""
            if a == b:
                r.append('<td class="self%s"></td>' % oc)
                continue
            rel, h, f = cell(st, ev, a, b)
            used.add(rel)
            sym, col = MARK[rel]
            k = "%s>%s" % (a, b)
            data[k] = {"h": h, "f": [[n, v if n.startswith(("Words", "What they")) else cap(v)]
                                     for n, v in f]}
            name = {"gap": "not judged", "part": "part of", "off": "not needed"}.get(rel, rel)
            r.append('<td class="%s%s"><button class="c-%s%s" data-k="%s" aria-label="%s: %s" '
                     'title="%s">%s</button></td>'
                     % ("col-out" if oc else "", oc, col, " kill" if rel in C.KILLS else "", k,
                        E(h), name.replace("_", " "), name.replace("_", " "), sym))
        rows.append("".join(r) + "</tr>")
    head = "".join('<th scope="col" class="%s"><button class="%s" data-k="%s">%s</button></th>'
                   % ("o" if q in ev["out"] else "", "out-h" if q in ev["out"] else "", q, q)
                   for q in ids)
    n = len(ev["out"])
    p = ["<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport "
         "content='width=device-width,initial-scale=1'><title>Question matrix</title><style>",
         CSS, "</style><main><h1>", E(Q["Q1"]["text"]), "</h1>"]
    if st.get("notice"):
        p.append("<p><b>%s</b></p>" % E(st["notice"]))
    if ev["project"]:
        p.append('<div class="halt"><b>Project halted.</b> %s</div>' % E(ev["project"]))
    live = [q for q in ids if q not in ev["out"]]
    p.append("<p>%d of %d questions stand, %d of them answered. %d fell and %d %s halted.</p>"
             % (len(live), len(ids), sum(state(st, ev, q) == "Answered" for q in live), n,
                sum(ev["status"][q] == "halted" for q in live),
                "is" if sum(ev["status"][q] == "halted" for q in live) == 1 else "are"))
    p.append("<h2>What each answer does to every question</h2><p class=dim>Read across: the "
             "answer in the row acts on the question in the column. Where there is no answer yet, "
             "the cell shows how the two wordings relate. Click anything for the reasons.</p>")
    p.append('<div class="bar"><span>%d crossed out</span>' % n)
    if n:
        p.append('<button class="sw" id="h" aria-pressed="false" data-n="crossed-out questions">'
                 'Hide crossed-out questions</button>')
    p.append("</div><div class=cols><div><div class=box><table><thead><tr><th></th>%s</tr></thead>"
             "<tbody>%s</tbody></table></div><div class=legend>" % (head, "".join(rows)))
    words = dict(C.PAIR, **C.EFFECT)
    words.update(part="part of the other", gap="not judged yet, so the gate is closed",
                 none="no effect", needs="row needs column", needed_by="column needs row")
    for k, (sym, col) in MARK.items():
        if k in used and k != "off":
            p.append('<span><b class="c-%s">%s</b>%s</span>' % (col, sym, E(words[k])))
    p.append("</div></div><aside id=p aria-live=polite><h3>Click a question or a cell</h3>"
             "<p class=dim>The reasons, the exact words they rest on, and the best case against "
             "them appear here.</p></aside></div>")
    if ev["out"]:
        p.append("<h2>Questions that fell, and what felled them</h2><ol class=f>")
        for q in sorted(ev["out"], key=C.qkey):
            by = [b for b in ev["by"].get(q, []) if b != "grill"]
            p.append('<li><button data-k="%s"><span class=id>%s</span><s>%s</s><br><b>%s</b>%s '
                     '%s</button></li>' % (("%s>%s" % (by[0], q)) if by and ev["out"][q] !=
                     "orphaned" else q, q, E(Q[q]["text"]), E(STATE[ev["out"][q]]),
                     E(", because of %s." % ", ".join(by) if by else "."), E(cap(ev["why"][q]))))
        p.append("</ol>")
    if ev["issues"]:
        p.append("<h2>Halted until you decide</h2><ol class=f>")
        for i in ev["issues"]:
            k = "issue:" + i["key"]
            data[k] = {"h": i["text"], "f": [["The question for you", i["ask"]],
                       ["Holds up", ", ".join(i["halts"])]] +
                       ([["Your choices", ", ".join(i["options"])]] if i["options"] else [])}
            p.append('<li><button data-k="%s"><b>%s</b><br>%s</button></li>'
                     % (E(k), E(i["text"]), E(i["ask"])))
        p.append("</ol>")
    p.append('</main><script type="application/json" id=d>%s</script><script>%s</script></html>'
             % (json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"), JS))
    return "".join(p)
