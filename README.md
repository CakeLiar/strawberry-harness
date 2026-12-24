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

For macOS and Linux. You need git and Python 3.9 or later.

**One line.** Installs it in every app it finds, OpenCode or Claude Code:

```sh
curl -fsSL https://raw.githubusercontent.com/CakeLiar/strawberry-harness/main/install.sh | sh
```

**One app only:**

```sh
curl -fsSL https://raw.githubusercontent.com/CakeLiar/strawberry-harness/main/install.sh | sh -s -- opencode
```

```sh
curl -fsSL https://raw.githubusercontent.com/CakeLiar/strawberry-harness/main/install.sh | sh -s -- claude
```

**If you would rather read it first:**

```sh
git clone https://github.com/CakeLiar/strawberry-harness.git ~/.strawberry-harness
~/.strawberry-harness/install.sh both
```

**Uninstall.** Your research is not touched:

```sh
~/.strawberry-harness/install.sh uninstall
```

All of them use a clone at `~/.strawberry-harness`. Keep it: updates are pulled into it, then copied to your apps. Running an install line again is safe, and brings you up to date.

Then ask your agent to use `strawberry-matrix`, or drive it by hand:

```sh
python3 ~/.strawberry-harness/strawberry-matrix/scripts/matrix.py new "Does posting at night raise saves on short videos?"
python3 ~/.strawberry-harness/strawberry-matrix/scripts/matrix.py next
```

## Updates

New commits on GitHub are looked for at two moments: when a session starts in your agent app, and when you open a new question. If there are any, your agent lists them and asks: update now, always, later, or never.

```
cd ~/.strawberry-harness/strawberry-matrix/scripts
python3 update.py check       # anything new?
python3 update.py apply       # pull it now
python3 update.py auto on     # always pull without asking
python3 update.py session off # no check at session start
```

- **Tested first.** The new version has to run on your machine before it replaces the old one.
- **Not mid-project.** Automatic pulls wait while a project you touched in the last day is still open, so its rules don't change half way. You are told that they are waiting.
- **Your edits are safe.** If you changed an installed copy, it is moved to `skill-backups/` first. A clone with unsaved changes or commits of its own is left alone.
- **A failed check says so.** Being offline is never reported as being up to date.

Updating runs code from this repository on your computer. With `auto on` you trust every future commit here, so leave it off if you would rather read them first. The update check is the only time the scripts use the network. To turn it off, run `update.py never`.

**What the installer adds for the session check.** In Claude Code, one `SessionStart` entry in `~/.claude/settings.json`; your old file is copied to `~/.claude/skill-backups/` first. In OpenCode 2, one file: `~/.config/opencode/plugins/strawberry-update.js`. `update.py session off` removes both. If you delete one yourself, later updates won't put it back.

If you uploaded the skill to the Claude app as a file, it can't update itself. Upload the new version instead.

## What it can't do

- It can't tell whether words recorded as yours really came from you.
- It checks that every judgment is complete, quoted and challenged. It can't check that the judgment is right.
- The tangle check reads English only. For other languages, the word, grill, pair and effect gates still apply.
- The matrix grows with the square of the number of questions. Around ten questions is comfortable.

## Tests

```
pip install pytest && python3 -m pytest tests
```

## License

[MIT](LICENSE)
