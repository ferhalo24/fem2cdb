"""Command-line entry point. Reading and writing are not implemented yet."""

import argparse

from fem2cdb import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fem2cdb",
        description="Translate the mesh of a HyperMesh .fem deck into Ansys formats.",
    )
    parser.add_argument("input", help="input .fem file")
    parser.add_argument("-o", "--output", help="output file (default: input name with new extension)")
    parser.add_argument("--format", choices=["cdb", "inp", "bdf"], default="cdb")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    print(f"fem2cdb {__version__}: reading {args.input} is not implemented yet.")
    return 1
