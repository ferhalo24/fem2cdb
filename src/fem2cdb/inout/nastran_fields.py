"""Low-level Nastran bulk data parsing: lines -> cards -> field values.

Supported so far: free-field format (comma separated), continuation lines
(``+`` / ``*`` / blank first field), ``$`` comments and shorthand reals such
as ``1.4210854715202-14``. Small and large fixed-field formats come later.

This module knows nothing about specific cards (GRID, CHEXA, ...); that is
``fem_reader.py``'s job.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from collections.abc import Iterable, Iterator, Sequence

# Number of data fields on one logical Nastran line (fields 2-9).
DATA_FIELDS_PER_LINE = 8

_REAL_RE = re.compile(
    r"""^
    (?P<mant>[+-]?(?:\d+\.\d*|\.\d+|\d+))
    (?:
        [EeDd](?P<exp>[+-]?\d+)     # 1.0E-14, 1.0D-14, 1.0E5
      | (?P<short>[+-]\d+)          # shorthand: 1.0-14, 1.5+3
    )?
    $""",
    re.VERBOSE,
)


@dataclass(frozen=True)
class Card:
    """One bulk data entry with continuations merged.

    ``fields`` holds the raw (stripped) data fields 2-9 of every physical
    line, in order, without the card name and without continuation markers.
    Trailing blank fields are removed. ``line`` is the 1-based line number
    of the first line of the card in the input.
    """

    name: str
    fields: tuple[str, ...]
    line: int = 0

    def field(self, index: int) -> str:
        """Data field by 0-based index; blank if beyond the end."""
        return self.fields[index] if index < len(self.fields) else ""


@dataclass(frozen=True)
class Comment:
    """A ``$`` comment line (the text after the leading ``$``, stripped)."""

    text: str
    line: int = 0


# --- field values ---------------------------------------------------------

def parse_real(text: str, default: float | None = None) -> float | None:
    """Parse a Nastran real, including shorthand exponents.

    ``"1.0-14"`` -> 1e-14, ``"-2.5+3"`` -> -2500.0, ``"1.0D2"`` -> 100.0.
    A blank field returns ``default``.
    """
    s = text.strip()
    if not s:
        return default
    m = _REAL_RE.match(s)
    if not m:
        raise ValueError(f"not a real number: {text!r}")
    exp = m.group("exp") or m.group("short")
    value = m.group("mant") + (f"e{exp}" if exp else "")
    return float(value)


def parse_int(text: str, default: int | None = None) -> int | None:
    """Parse a Nastran integer. A blank field returns ``default``."""
    s = text.strip()
    if not s:
        return default
    try:
        return int(s)
    except ValueError:
        raise ValueError(f"not an integer: {text!r}") from None


# --- lines -> bulk section ------------------------------------------------

def bulk_section(lines: Sequence[str]) -> Iterator[tuple[int, str]]:
    """Yield ``(line_number, line)`` for the bulk data section.

    Starts after ``BEGIN BULK`` (or at the top if there is none) and stops at
    ``ENDDATA``; everything after it (HyperMesh's XML block) is ignored.
    Line endings are stripped.
    """
    start = 0
    for i, raw in enumerate(lines):
        if raw.strip().upper().startswith("BEGIN BULK"):
            start = i + 1
            break
    for i in range(start, len(lines)):
        line = lines[i].rstrip("\r\n")
        if line.strip().upper().startswith("ENDDATA"):
            return
        yield i + 1, line


# --- bulk lines -> cards --------------------------------------------------

def _is_continuation(first_field: str) -> bool:
    return first_field == "" or first_field[0] in "+*"


def _split_free(line: str, lineno: int) -> list[str]:
    if "," not in line:
        raise ValueError(
            f"line {lineno}: fixed-field format is not supported yet: {line!r}"
        )
    return [f.strip() for f in line.split(",")]


def iter_entries(lines: Iterable[tuple[int, str]]) -> Iterator[Card | Comment]:
    """Turn numbered bulk lines into Cards and Comments, in input order.

    Comments found between a card and its continuation lines are yielded
    after that card.
    """
    name: str | None = None
    fields: list[str] = []
    start = 0
    pending: list[Comment] = []

    def finish() -> Iterator[Card | Comment]:
        nonlocal name, fields
        if name is not None:
            while fields and fields[-1] == "":
                fields.pop()
            yield Card(name, tuple(fields), start)
        name, fields = None, []
        yield from pending
        pending.clear()

    for lineno, line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("$"):
            comment = Comment(stripped[1:].strip(), lineno)
            if name is None:
                yield comment
            else:
                pending.append(comment)
            continue
        # Inline comment after data.
        if "$" in line:
            line = line[: line.index("$")]
        parts = _split_free(line, lineno)
        data = parts[1 : 1 + DATA_FIELDS_PER_LINE]
        data += [""] * (DATA_FIELDS_PER_LINE - len(data))
        if _is_continuation(parts[0]):
            if name is None:
                raise ValueError(f"line {lineno}: continuation without a parent card")
            fields.extend(data)
        else:
            yield from finish()
            name, fields, start = parts[0].upper(), data, lineno
    yield from finish()


def read_entries(lines: Sequence[str]) -> Iterator[Card | Comment]:
    """Cards and comments of the bulk data section of a whole deck."""
    return iter_entries(bulk_section(lines))
