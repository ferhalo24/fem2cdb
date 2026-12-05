r"""Convert a HyperMesh .fem mesh to an Ansys file: set the paths below, then run.

How to use:
  1. Set INPUT_PATH to your .fem file (HyperMesh: export as OptiStruct).
  2. Set OUTPUT_PATH to where you want the result. The extension picks the
     format: .cdb for Workbench External Model, .inp for MAPDL, .bdf for Nastran.
  3. Run this file: press Run in VS Code, or type `py run_fem2cdb.py`.

No installation needed: this script uses the fem2cdb code in the src folder
next to it. Relative paths are taken from this script's folder.
Windows paths: keep the r before the quotes, e.g. r"C:\Users\me\model.fem".
"""

# ---- Set your files here ------------------------------------------------
INPUT_PATH = r"model.fem"
OUTPUT_PATH = r"model.cdb"
# -------------------------------------------------------------------------

import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))

from fem2cdb.fem2cdb_main import WRITERS, convert  # noqa: E402


def run(input_path: str | Path, output_path: str | Path) -> int:
    """Convert ``input_path`` to ``output_path``. Returns 0 on success, 1 on error."""
    src = Path(input_path)
    out = Path(output_path)
    if not src.is_absolute():
        src = HERE / src
    if not out.is_absolute():
        out = HERE / out

    fmt = out.suffix.lower().lstrip(".")
    if fmt not in WRITERS:
        print(f"Error: OUTPUT_PATH must end in .cdb, .inp or .bdf, not {out.suffix or 'nothing'!r}")
        return 1
    if not src.is_file():
        print(f"Error: input file not found: {src}")
        print("Check INPUT_PATH at the top of run_fem2cdb.py.")
        return 1

    skipped: Counter = Counter()
    try:
        mesh = convert(src, out, fmt, skipped)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}")
        return 1

    print(f"Done: wrote {len(mesh.nodes)} nodes and {len(mesh.elements)} elements to {out}")
    if skipped:
        names = ", ".join(f"{name} x{n}" for name, n in sorted(skipped.items()))
        print(f"Skipped (not mesh): {names}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run(INPUT_PATH, OUTPUT_PATH))
