"""
Tests for GABE and RECP Binary Parsers
=====================================
Verifies parsing of valid, truncated, empty, and malformed files.
"""

import os
from unittest.mock import patch, MagicMock
import pytest

from isimpa_mcp.gabe_parser import (
    parse_gabe_file,
    parse_recp_file,
    parse_gabe_binary_native,
    parse_gabe_with_libsimpa
)


def test_parse_gabe_missing_file():
    with pytest.raises(FileNotFoundError):
        parse_gabe_file("/non/existent/results.gabe")


def test_parse_gabe_native_synthetic(sample_gabe_file):
    res = parse_gabe_binary_native(sample_gabe_file)
    assert res["parser"] == "native_fallback"
    assert res["raw_byte_length"] > 0
    assert "columns" in res
    assert "TC" in res["columns"]


def test_parse_gabe_empty_file(tmp_path):
    empty_file = str(tmp_path / "empty.gabe")
    with open(empty_file, "wb") as f:
        pass
    res = parse_gabe_binary_native(empty_file)
    assert res["columns"] == []
    assert res.get("warning") == "File is empty"


@patch("subprocess.run")
def test_parse_gabe_with_libsimpa_success(mock_subproc, sample_gabe_file, tmp_path):
    mock_subproc.return_value = MagicMock(
        returncode=0,
        stdout='{"columns": ["TC", "TR_Sabine"], "raw_table": [], "rows": {}}'
    )
    fake_py = str(tmp_path / "python.exe")
    with open(fake_py, "w") as f:
        f.write("")
    fake_libsimpa = tmp_path / "libsimpa"
    os.makedirs(str(fake_libsimpa), exist_ok=True)

    res = parse_gabe_with_libsimpa(sample_gabe_file, isimpa_python=fake_py)
    assert res is not None
    assert "columns" in res
    assert res["columns"] == ["TC", "TR_Sabine"]


def test_parse_recp_missing_file():
    with pytest.raises(FileNotFoundError):
        parse_recp_file("/non/existent/sound.recp")


def test_parse_recp_valid_file(sample_recp_file):
    res = parse_recp_file(sample_recp_file)
    assert res["samples_count"] == 100
    assert len(res["sample_preview"]) == 20
    assert res["total_bytes"] == 32 + (100 * 4)


def test_parse_recp_truncated_file(sample_truncated_recp):
    res = parse_recp_file(sample_truncated_recp)
    assert res["samples_count"] == 0
    assert "warning" in res
    assert "truncated" in res["warning"]
