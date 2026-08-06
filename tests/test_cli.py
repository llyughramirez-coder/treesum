"""Tests for the command-line interface."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from treesum import __version__
from treesum.cli import EXIT_ERROR, EXIT_OK, build_parser, main


def run_json(argv: list[str], capsys) -> dict:
    """Run the tool with --json and return the parsed output."""
    assert main([*argv, "--json"]) == EXIT_OK
    return json.loads(capsys.readouterr().out)


class TestMetadata:
    def test_reports_its_version(self, capsys):
        with pytest.raises(SystemExit) as raised:
            main(["--version"])
        assert raised.value.code == 0
        assert capsys.readouterr().out.strip() == f"treesum {__version__}"

    def test_offers_help(self, capsys):
        with pytest.raises(SystemExit) as raised:
            main(["--help"])
        assert raised.value.code == 0
        assert "summarize" in capsys.readouterr().out.lower()

    def test_the_parser_can_be_built_on_its_own(self):
        assert build_parser().prog == "treesum"


class TestNormalRuns:
    def test_summarizes_a_directory(self, build_tree, capsys):
        root = build_tree({"a.txt": 10, "b/c.txt": 20})
        assert main([str(root)]) == EXIT_OK
        out = capsys.readouterr().out
        assert str(root) in out
        assert "30 B" in out

    def test_writes_json_when_asked(self, build_tree, capsys):
        root = build_tree({"a.txt": 10, "b/c.txt": 20})
        payload = run_json([str(root)], capsys)
        assert payload["files"] == 2
        assert payload["directories"] == 1
        assert payload["total_size"] == 30

    def test_defaults_to_the_working_directory(self, build_tree, monkeypatch, capsys):
        root = build_tree({"here.txt": 4})
        monkeypatch.chdir(root)
        assert run_json([], capsys)["files"] == 1

    def test_reports_an_empty_directory_without_complaint(self, build_tree, capsys):
        payload = run_json([str(build_tree({}))], capsys)
        assert payload["files"] == 0
        assert payload["by_extension"] == []

    def test_writes_nothing_to_stderr_on_success(self, build_tree, capsys):
        main([str(build_tree({"a.txt": 1}))])
        assert capsys.readouterr().err == ""


class TestOptions:
    def test_top_limits_the_largest_list(self, build_tree, capsys):
        root = build_tree({f"f{i}.txt": i for i in range(1, 8)})
        assert len(run_json([str(root), "--top", "2"], capsys)["largest"]) == 2

    def test_top_defaults_to_five(self, build_tree, capsys):
        root = build_tree({f"f{i}.txt": i for i in range(1, 8)})
        assert len(run_json([str(root)], capsys)["largest"]) == 5

    def test_exclude_skips_matching_files(self, build_tree, capsys):
        root = build_tree({"keep.py": 1, "drop.log": 1})
        payload = run_json([str(root), "-x", "*.log"], capsys)
        assert payload["files"] == 1
        assert [group["suffix"] for group in payload["by_extension"]] == [".py"]

    def test_exclude_can_be_given_more_than_once(self, build_tree, capsys):
        root = build_tree({"keep.py": 1, "a.log": 1, "b.tmp": 1})
        payload = run_json([str(root), "-x", "*.log", "-x", "*.tmp"], capsys)
        assert payload["files"] == 1

    def test_max_depth_stops_the_walk(self, build_tree, capsys):
        root = build_tree({"top.txt": 1, "a/inner.txt": 1})
        assert run_json([str(root), "--max-depth", "0"], capsys)["files"] == 1

    def test_short_options_work_too(self, build_tree, capsys):
        root = build_tree({"top.txt": 1, "a/inner.txt": 1, "drop.log": 1})
        payload = run_json([str(root), "-d", "0", "-x", "*.log", "-t", "1"], capsys)
        assert payload["files"] == 1
        assert len(payload["largest"]) == 1


class TestFailures:
    def test_a_missing_directory_is_an_error(self, tmp_path, capsys):
        assert main([str(tmp_path / "nowhere")]) == EXIT_ERROR
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.startswith("treesum: ")
        assert "no such directory" in captured.err

    def test_a_file_instead_of_a_directory_is_an_error(self, build_tree, capsys):
        root = build_tree({"a.txt": 1})
        assert main([str(root / "a.txt")]) == EXIT_ERROR
        assert "not a directory" in capsys.readouterr().err

    def test_a_negative_depth_is_an_error(self, build_tree, capsys):
        assert main([str(build_tree({})), "--max-depth", "-1"]) == EXIT_ERROR
        assert "max_depth" in capsys.readouterr().err

    def test_a_negative_top_is_an_error(self, build_tree, capsys):
        assert main([str(build_tree({})), "--top", "-1"]) == EXIT_ERROR
        assert "top" in capsys.readouterr().err

    def test_an_unknown_option_is_rejected_by_argparse(self, build_tree):
        with pytest.raises(SystemExit) as raised:
            main([str(build_tree({})), "--nope"])
        assert raised.value.code != 0


class TestInstalledEntryPoint:
    def test_runs_as_a_module(self, build_tree):
        root = build_tree({"a.txt": 5})
        source = Path(__file__).resolve().parents[1] / "src"
        environment = dict(os.environ, PYTHONPATH=str(source))
        completed = subprocess.run(
            [sys.executable, "-m", "treesum", str(root), "--json"],
            capture_output=True,
            text=True,
            env=environment,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
        assert json.loads(completed.stdout)["files"] == 1
