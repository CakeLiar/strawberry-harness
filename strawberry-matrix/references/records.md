# The files you write

Each command takes one JSON file. `turn` is the number that `say` printed.

## definitions: `define`

```json
{"definitions": [
   {"term": "night", "means": "between 22:00 and 04:00 where the viewer lives", "turn": "T2"},
   {"term": "saves", "means": "the total for one account", "turn": "T4", "for": ["Q3"]}],
 "plain": {"words": ["posting", "videos"], "turn": "T3"}}
```

- `means` must appear word for word in that turn, or have been offered first and then accepted.
- `for` limits a meaning to some questions. Two meanings of one word halt every question that uses it until the person confirms that this is intended.
- Words like "good", "impact", "engaging" or "short" can never be plain.
- Changing a definition reopens every question that uses the word.

## grill: `grill`

```json
{"Q3": {
  "objection": "The best case that this question makes no sense, in one sentence",
  "premises": [{"text": "some hours bring saves", "result": "holds", "why": "seen in source S2"}],
  "category": {"result": "holds", "why": "an hour can have a number of saves"},
  "answerable": {"result": "holds", "why": "a count per hour would show it",
                 "answers": ["one hour stands out", "no hour stands out"]}}}
```

- `result` is `holds`, `fails` or `unclear`. You do not write a verdict; the script works it out.
- Any `fails`: the question makes no sense and is crossed out. If it is the main question, the project halts.
- Any `unclear`: the question halts. To clear it later, add `"turn"` to that item.
- `premises` lists what the question takes for granted. "Why does X happen?" takes for granted that X happens. If there are truly none, give `"premises": []` and `"no_premises_because"`.
- `category`: can this kind of thing have this kind of property at all?

## questions: `add`

```json
{"questions": [{"text": "Do viewers watch at night?", "why": "what it is for", "parent": "Q1"}]}
```

## pairs: `pairs`

```json
{"from": "Q2", "to": {"Q3": {"rel": "needed_by", "why": "no viewers, no best hour"},
                      "Q4": {"rel": "none"}}}
```

`needs` (Q2 needs Q3), `needed_by`, `same`, `overlaps`, `conflicts`, `none`. Give each pair once. `none` needs a `why` when the two share a word that matters. A part and its parent are never compared.

## answer: `answer`

```json
{"id": "Q2", "text": "The answer, in full sentences", "level": "measured", "rests_on": ["C1", "S4"]}
```

`level`: `measured` (you computed it), `reported` (a source says it), `inferred` (reasoned from other evidence), `unresolved` (looked, still open).

## effects: `effects`

```json
{"from": "Q2", "to": {
  "Q3": {"rel": "irrelevant",
         "why": "with saves spread evenly there is no best hour",
         "because": "saves were spread evenly",
         "hits": "Which hour of the night",
         "still_matters_if": "the spread hid a peak within one country"},
  "Q4": {"rel": "none", "why": "language does not depend on the hour"}}}
```

- `because`: copied from the answer. Needed for everything except `none`.
- `hits`: copied from the other question or from its premises; for `supports` and `contradicts`, from its answer. Needed for everything except `none`, `informs` and `answers`.
- `still_matters_if`: the best case that the question should live. Needed for `answers`, `irrelevant` and `nonsensical`.

## Decisions by the person

```
matrix.py reword Q3 "new wording" --turn T6     the wording must be theirs, or offered and accepted
matrix.py decide Q3 drop --turn T6              drop a question
matrix.py decide effect-Q2-Q3 keep --turn T6    overrule an answer's effect
matrix.py decide overlaps-Q2-Q3 keep --turn T6  settle a doubt, by the key that `next` prints
matrix.py decide project stop --turn T6         end the project (resume to reopen)
matrix.py withdraw Q2 --why "bad sample"        take an answer back; what it felled returns
```

A turn counts only if it was said after the thing it settles last changed.

## How the script settles conflicts

1. An answer loses its force when its own question makes no sense. What it had taken out comes back.
2. A question that is merely irrelevant keeps its answer, and that answer keeps its force, because it is still true.
3. When answers undo each other in a circle, none of them wins. All of them halt and the person decides.
4. Parts of a question that fell, fall with it.

## roles.json (optional)

In the working folder or in the project folder. `next` prints the name beside each step.

```json
{"orchestrator": "the main model", "griller": "...", "researcher": "...", "skeptic": "...", "synthesizer": "..."}
```
