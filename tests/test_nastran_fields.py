"""Tests for low-level Nastran field parsing (free-field format)."""

from pathlib import Path

import pytest

from fem2cdb.inout.nastran_fields import (
    Card,
    Comment,
    bulk_section,
    iter_entries,
    parse_int,
    parse_real,
    read_entries,
)

DATA = Path(__file__).parent / "data"


# --- reals and integers ---------------------------------------------------

@pytest.mark.parametrize(
    "text, expected",
    [
        ("10.0", 10.0),
        ("0.0", 0.0),
        ("-3.5", -3.5),
        ("1.", 1.0),
        (".5", 0.5),
        ("7", 7.0),
        ("1.0E-14", 1.0e-14),
        ("1.0e+3", 1000.0),
        ("1.0D2", 100.0),
        ("1.0-14", 1.0e-14),
        ("1.4210854715202-14", 1.4210854715202e-14),
        ("-2.5+3", -2500.0),
        ("+.5-1", 0.05),
        ("  4.0  ", 4.0),
    ],
)
def test_parse_real(text, expected):
    assert parse_real(text) == pytest.approx(expected, rel=1e-15, abs=0)


def test_parse_real_blank_gives_default():
    assert parse_real("") is None
    assert parse_real("   ", 0.0) == 0.0


@pytest.mark.parametrize("text", ["abc", "1.0-", "1..0", "1.0E", "--1.0"])
def test_parse_real_rejects_garbage(text):
    with pytest.raises(ValueError):
        parse_real(text)


def test_parse_int():
    assert parse_int("42") == 42
    assert parse_int(" -3 ") == -3
    assert parse_int("") is None
    assert parse_int("", 0) == 0
    with pytest.raises(ValueError):
        parse_int("1.0")


# --- bulk section ---------------------------------------------------------

def test_bulk_section_bounds_and_crlf():
    lines = ["SOL 101\r\n", "BEGIN BULK\r\n", "GRID,1\r\n", "ENDDATA\r\n", "<xml/>\r\n"]
    assert list(bulk_section(lines)) == [(3, "GRID,1")]


def test_bulk_section_without_begin_bulk():
    assert list(bulk_section(["GRID,1", "ENDDATA", "junk"])) == [(1, "GRID,1")]


# --- cards ----------------------------------------------------------------

def cards(text):
    return [e for e in iter_entries(enumerate(text.splitlines(), 1)) if isinstance(e, Card)]


def test_free_field_grid():
    (card,) = cards("GRID,1,,10.0,0.0,0.0,")
    assert card.name == "GRID"
    assert card.fields == ("1", "", "10.0", "0.0", "0.0")
    assert card.field(1) == "" and card.field(7) == ""


def test_continuation_plus_and_blank_and_star():
    for marker in ["+", "+C1", "*", ""]:
        (card,) = cards(f"CHEXA,1,0,1,2,3,4,5,6,\n{marker},7,8,")
        assert card.fields == ("1", "0", "1", "2", "3", "4", "5", "6", "7", "8")


def test_short_parent_line_is_padded_before_continuation():
    # Parent line with fewer than 8 data fields: continuation data still
    # starts at data field 9.
    (card,) = cards("CTEST,1,2\n+,3")
    assert card.fields == ("1", "2", "", "", "", "", "", "", "3")


def test_name_is_uppercased_and_inline_comment_stripped():
    (card,) = cards("grid,5,,1.0,2.0,3.0 $ note, with comma")
    assert card.name == "GRID"
    assert card.fields == ("5", "", "1.0", "2.0", "3.0")


def test_comment_between_parent_and_continuation():
    entries = list(iter_entries(enumerate(
        ["CHEXA,1,0,1,2,3,4,5,6,", "$ in between", "+,7,8,", "GRID,1,,0.,0.,0."], 1)))
    assert [type(e) for e in entries] == [Card, Comment, Card]
    assert entries[0].fields[-2:] == ("7", "8")
    assert entries[1].text == "in between"
    assert entries[2].line == 4


def test_orphan_continuation_raises():
    with pytest.raises(ValueError, match="continuation without a parent"):
        cards("+,1,2")


def test_fixed_field_not_supported_yet():
    with pytest.raises(ValueError, match="fixed-field"):
        cards("GRID           1               0.0     0.0     0.0")


# --- the sample deck --------------------------------------------------------

@pytest.mark.parametrize("newline", [None, ""])  # universal newlines and raw CRLF
def test_one_hex_free(newline):
    with open(DATA / "one_hex_free.fem", newline=newline) as f:
        entries = list(read_entries(f.readlines()))

    card_list = [e for e in entries if isinstance(e, Card)]
    comments = [e.text for e in entries if isinstance(e, Comment)]

    assert [c.name for c in card_list] == ["GRID"] * 8 + ["CHEXA"]
    assert comments[0].startswith("HMCOMP ID")
    assert comments[-1].startswith("HMNAME COMP")
    assert not any("after ENDDATA" in c for c in comments)

    grid4 = card_list[3]
    assert parse_int(grid4.field(0)) == 4
    assert parse_real(grid4.field(2)) == pytest.approx(1.0e-14)
    assert parse_real(grid4.field(3)) == 10.0

    hexa = card_list[-1]
    assert [parse_int(f) for f in hexa.fields] == [1, 0, 1, 2, 3, 4, 5, 6, 7, 8]
    assert hexa.line == 12
