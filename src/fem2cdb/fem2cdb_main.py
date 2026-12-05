"""Main entry point: read a .fem deck and write its mesh as .cdb, .inp or .bdf.

    fem2cdb input.fem -o output.cdb
    fem2cdb input.fem -o output.inp
    fem2cdb input.fem -o output.bdf
    python -m fem2cdb input.fem -o mesh.txt --format inp

The format comes from ``--format`` or, if omitted, from the output file's
extension. Node coordinates are converted to the global system before
writing, so the output does not depend on CORD2R/C/S systems.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from fem2cdb import __version__
from fem2cdb.core.coordinates import to_global
from fem2cdb.inout.apdl_writer import write_apdl
from fem2cdb.inout.bdf_writer import write_bdf
from fem2cdb.inout.cdb_writer import write_cdb
from fem2cdb.inout.fem_reader import read_fem
from fem2cdb.mesh import Mesh

WRITERS = {"bdf": write_bdf, "cdb": write_cdb, "inp": write_apdl}


def convert(input_path: str | Path, output_path: str | Path, fmt: str,
            skipped: Counter | None = None) -> Mesh:
    """Read ``input_path``, convert nodes to global and write ``output_path``
    in format ``fmt`` (``"bdf"``, ``"cdb"`` or ``"inp"``). Returns the mesh written.

    Cards the reader does not handle are counted by name in ``skipped``.
    """
    if fmt not in WRITERS:
        raise ValueError(f"unknown format {fmt!r}; choose from {', '.join(WRITERS)}")
    mesh = to_global(read_fem(input_path, skipped))
    WRITERS[fmt](mesh, output_path)
    return mesh


def _format_from(output: Path) -> str | None:
    suffix = output.suffix.lower().lstrip(".")
    return suffix if suffix in WRITERS else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fem2cdb",
        description="Translate the mesh of a HyperMesh .fem deck into Ansys formats.",
    )
    parser.add_argument("input", help="input .fem file")
    parser.add_argument("-o", "--output", required=True, help="output file")
    parser.add_argument("-f", "--format", choices=sorted(WRITERS),
                        help="output format (default: from the output file's extension)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    output = Path(args.output)
    fmt = args.format or _format_from(output)
    if fmt is None:
        parser.error(f"cannot tell the format from {output.name!r}; use --format")

    skipped: Counter = Counter()
    try:
        mesh = convert(args.input, output, fmt, skipped)
    except (OSError, ValueError) as exc:
        print(f"fem2cdb: error: {exc}", file=sys.stderr)
        return 1

    print(f"fem2cdb: wrote {len(mesh.nodes)} nodes, {len(mesh.elements)} elements "
          f"to {output} ({fmt})")
    if skipped:
        names = ", ".join(f"{name} x{n}" for name, n in sorted(skipped.items()))
        print(f"fem2cdb: skipped cards (not mesh): {names}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
