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
- Commit messages: a short summary line, a blank line, then a few lines on what changed and why.
- After every request, append a dated entry (`## YYYY-MM-DD: <request in a few words>`) to `claude_log.md` in the project root with: the request, what changed (files, commits), test results, and open questions. The log is local only and git-ignored; never commit it.

## Input facts (from the real HyperMesh export)
- Free-field format (`GRID,1,,10.0,0.0,0.0,`), Windows line endings (CRLF).
- `CHEXA` cards continue on a `+,` line.
- Shorthand reals appear, e.g. `1.4210854715202-14` means `1.4210854715202e-14`.
- Bulk data starts after `BEGIN BULK` and ends at `ENDDATA`; ignore everything after `ENDDATA` (HyperMesh appends an XML block).
- Property IDs may be 0. Group elements by `$HMCOMP ID n` / `$HMNAME COMP n "name"` comments instead of PID.

## Layout
```
src/fem2cdb/        fem2cdb_main.py (main entry point), mesh.py, __main__.py
src/fem2cdb/inout/  nastran_fields.py, fem_reader.py, cdb_writer.py, apdl_writer.py, bdf_writer.py
src/fem2cdb/core/   translator.py, coordinates.py, element_map.py, checks.py
tests/              test_*.py, data/ (tiny hand-written decks)
```

## Commands
- Install for development: `pip install -e . pytest`
- Test: `pytest`
- Run: `fem2cdb input.fem -o output.cdb` (or `python -m fem2cdb ...`). Entry point is `fem2cdb_main.main`; format is `cdb`, `inp` or `bdf`, from `--format` or the output extension.
