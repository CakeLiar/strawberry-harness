# Strawberry harness

A general research harness for AI agents. It isn't tied to a field, a model or an agent app: scripts hold the rules, and you choose who does the thinking.

The idea is simple. Models are good at reading, searching and judging, and bad at noticing that a question was never clear. So the harness puts hard gates between the steps. A model can't argue its way past them, because plain scripts open and close them, the same way every time.

## You choose who plays each role

Any role can be any model, agent or person, and one can play several.

| Role | What it does | For example |
|---|---|---|
| **Orchestrator** | Talks to you, follows `next`, hands out the work | A strong LLM with a long context |
| **Griller** | Questions the questions: what do they take for granted, can they be answered? | The orchestrator, or a second model |
| **Researchers** | Look for evidence on one question each, in parallel | Several cheap, fast subagents |
| **Skeptic** | Tries to overturn findings, and judges what each answer does to the other questions | A different model from the researchers |
| **Synthesizer** | Writes the main answer from what still stands | A model that writes well |
| **You** | Decide what your words mean, and settle whatever is halted | Never a model |

Copy `roles.example.json` to `roles.json` in your working folder and write in your own setup. `next` then names who should do each step. The file is a set of labels: the harness doesn't start models itself. Your agent app does that, such as OpenCode, Claude Code or your own scripts.

## What is in here

| Part | State |
|---|---|
| `strawberry-matrix/` | The question gates and the interaction matrix. Works alone, tested. |
| `strawberry-ask/` | The full research loop: grill, search, counter-findings, confidence bands, vault, live map, report. **Not in this repository yet.** [INTEGRATION.md](INTEGRATION.md) says how to join the two. |

## How the matrix works

1. **Words.** You define every word that matters. The model can't do it for you.
2. **Tangles.** Two questions in one, "it" with no referent, "better" without "than": halted.
3. **Grill.** A question that rests on something false makes no sense and is crossed out. If that is the main question, the whole project halts.
4. **Pairs.** Every two questions are compared before research: the same, tangled, in conflict, or one needs the other.
5. **Research**, only on questions whose gates are open.
6. **Effects.** Each answer is checked against every other question. It can support or contradict another answer, force a rewording, or take a question out because it is already answered, no longer matters or no longer makes sense.
7. **Report**, only once nothing is halted, unchecked or contradictory.

If one question is unclear, only that question and those that need it halt. The rest go on. You are asked an exact question, and your reply is recorded.

Nothing disappears. A question that fell stays in the matrix, crossed out, with the words that felled it and the best case that it should have lived. Withdraw the answer, and the question comes back.

`example/matrix.html` shows a run on invented data. Download it and open it in a browser.

## Install

Python 3.9 or later. Nothing else to install, and the scripts make no network calls.

```
./install.sh opencode     # ~/.config/opencode/skills
./install.sh claude       # ~/.claude/skills
./install.sh both
```

Then ask your agent to use `strawberry-matrix`, or drive it by hand:

```
python3 strawberry-matrix/scripts/matrix.py new "Does posting at night raise saves on short videos?"
python3 strawberry-matrix/scripts/matrix.py next
```

## What it can't do

- It can't tell whether words recorded as yours really came from you.
- It checks that every judgment is complete, quoted and challenged. It can't check that the judgment is right.
- The tangle check reads English only. For other languages, the word, grill, pair and effect gates still apply.
- The matrix grows with the square of the number of questions. Around ten questions is comfortable.

## Tests

```
pip install pytest && python3 -m pytest tests
```
