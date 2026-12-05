"""Smoke tests: the package imports and the entry point starts."""

from pathlib import Path

import pytest

from fem2cdb import __version__
from fem2cdb.fem2cdb_main import main

DATA = Path(__file__).parent / "data"


def test_version():
    assert __version__ == "0.1.0"


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "0.1.0" in capsys.readouterr().out


def test_sample_deck_exists():
    text = (DATA / "one_hex_free.fem").read_text()
    assert "CHEXA" in text and "ENDDATA" in text
