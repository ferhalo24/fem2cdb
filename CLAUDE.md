# fem2cdb: agent instructions

fem2cdb translates the **mesh only** (nodes and elements) of a HyperMesh / OptiStruct `.fem` deck into Ansys formats (`.cdb` blocked, `.inp` APDL macro, `.bdf`). Materials, properties, loads and BCs are set up in Ansys, not here.

See `docs/structure.md` for the module diagram and build order.

## Rules
- Python 3.10+, **standard library only** for the tool. `pytest` for tests.
- Run `pytest` after every change. All tests must pass before committing.
- `mesh.py` is the neutral middle: readers only produce a `Mesh`, writers only consume one. Readers must not import writers and vice versa.
- Never change the node-order tables in `core/element_map.py` unless the geometric midside test passes for every element type.
- Keep test meshes tiny and hand-written in `tests/data/`. Never commit `TestMesh*.txt` or other local models.
- Mesh only: don't add loads, materials, properties or contacts without an explicit decision.
- Small, focused commits on a feature branch (e.g. `f/reading`), merged into `dev` by pull request. Never commit to `main` directly.
- When you give the user terminal commands, put them in a ready-to-copy code block, one command per line, with no prompts or comments inside the block.
- Commit messages: a short summary line, a blank line, then a few lines on what changed and why.
- After every request, append a dated entry (`## YYYY-MM-DD: <request in a few words>`) to `claude_log.md` in the project root with: the request, what changed (files, commits), test results, and open questions. The log is local only and git-ignored; never commit it.

## Input facts (from the real HyperMesh export)
- Free-field format (`GRID,1,,10.0,0.0,0.0,`), Windows line endings (CRLF).
- Element cards continue on `+,` lines (`CHEXA` 8 and `CTETRA` 10 take one, `CHEXA` 20 and `CPENTA` 15 take two).
- Shorthand reals appear, e.g. `1.4210854715202-14` means `1.4210854715202e-14`.
- Bulk data starts after `BEGIN BULK` and ends at `ENDDATA`; ignore everything after `ENDDATA` (HyperMesh appends an XML block).
- Property IDs may be 0. Group elements by `$HMCOMP ID n` / `$HMNAME COMP n "name"` comments instead of PID.

## Layout
```
run_fem2cdb.py      no-install script for students: set INPUT_PATH/OUTPUT_PATH, run;
                    adds src/ to sys.path and calls fem2cdb_main.convert
src/fem2cdb/        fem2cdb_main.py (entry point: CLI + convert = read → to_global → write),
                    mesh.py, __main__.py
src/fem2cdb/inout/  nastran_fields.py, fem_reader.py,
                    ansys_common.py (shared by the Ansys writers), cdb_writer.py,
                    apdl_writer.py, bdf_writer.py
src/fem2cdb/core/   coordinates.py, element_map.py
tests/              test_*.py, data/ (tiny hand-written decks)
```
There is one pipeline: `fem2cdb_main.convert()` (read → to_global → write). Don't add a separate orchestration module.
Planned, not written yet: `core/checks.py`, a report on the `Mesh` before writing (missing node references, unused nodes, collapsed elements, skipped-card summary).

## What is supported today
- Input: free-field `.fem` only (small/large fixed field not yet). Cards: `GRID`, `CHEXA` (8 and 20 nodes), `CPENTA` (6 and 15), `CTETRA` (4 and 10), `CORD2R/C/S`. Other cards are skipped and counted.
- Output: `.cdb` (blocked, layout matches MAPDL `CDWRITE`; imports in Workbench External Model), `.inp` (APDL), `.bdf`.
- Groups: one element component per HyperMesh component.

When you add or change a module, update this file, `docs/structure.md` and `README.MD` in the same branch.

## Git workflow
Branches: `main` = released versions (protected, changes only by PR), `dev` = integration (never delete), `f/<feature>` = one feature each.

Start a feature:
```
git checkout dev
git pull
git checkout -b f/<feature>
```
Finish a feature: commit, `git push -u origin f/<feature>`, open a PR `f/<feature>` → `dev`, merge it.

Release: open a PR `dev` → `main` and merge it. Keep `dev`.

Clean up after a feature is merged (delete the branch on GitHub's Branches page first):
```
git checkout dev
git pull
git fetch --prune
git branch -d f/<feature>
```
`git branch -d` refuses to delete a branch with unmerged work; that's a safety check, don't force it with `-D` unless you're sure.

## Commands
- Install for development: `pip install -e . pytest`
- Test: `pytest`
- Run: `fem2cdb input.fem -o output.cdb` (or `python -m fem2cdb ...`). Entry point is `fem2cdb_main.main`; format is `cdb`, `inp` or `bdf`, from `--format` or the output extension.
