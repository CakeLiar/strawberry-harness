# Wiring the matrix into strawberry-ask

`strawberry-ask` (the grill, search, counter-findings, bands, vault, live map and report) was built separately and is not in this repository yet. The matrix was written without its source at hand, so it works alone and talks through commands and exit codes. To join them:

1. Copy the package into this repository as `strawberry-ask/`, beside `strawberry-matrix/`, with its tests. Strawberry already finds sibling skills this way.
2. **Grill and lock.** When the question is split into parts, register them with `matrix.py add`. Pass the recorded turns on with `matrix.py say`, and the locked definitions with `matrix.py define`. `lock` must refuse unless `matrix.py check` exits 0.
3. **Before any search** for a part: `matrix.py may Q#`. Exit 3 skips that part. Exit 4 stops the run and prints the question for the person.
4. **After a finding has survived its counter-finding**, record it with `matrix.py answer`, with the claim ids in `rests_on`. `next` must then hand out the effects row before any other work, to a worker that did not write the answer.
5. **When a claim is corrected or withdrawn**, call `matrix.py withdraw` for every answer that rests on it.
6. **Before `integrate` and the report**: `matrix.py check --final` must exit 0.
7. **Live map and report.** `state.json` holds a `log` of every change. Crossed-out questions follow the same legend rules: always kept, can be hidden, and the number hidden stays on screen. The report lists them with what felled them.
8. **Updates.** Add `strawberry-ask` to `skills.txt` only once `update.py install` also handles its agents, its command and its vault choice. Until then the updater would copy the skill without them.
9. Add tests that try to pass each of these points with the gate closed.
