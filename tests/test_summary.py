"""Tests for reducing a scan to its totals."""

from __future__ import annotations

from pathlib import Path

import pytest

from treesum import Skipped, suffix_of, summarize


class TestTotals:
    def test_counts_the_files(self, make_result, make_entry):
        result = make_result([make_entry("a.py", 1), make_entry("b.py", 2)])
        assert summarize(result).file_count == 2

    def test_adds_up_the_sizes(self, make_result, make_entry):
        result = make_result([make_entry("a.py", 10), make_entry("b.py", 32)])
        assert summarize(result).total_size == 42

    def test_carries_the_scan_numbers_through(self, make_result, make_entry):
        result = make_result([make_entry("a/b.py", 1)], directories=4, max_depth=3)
        summary = summarize(result)
        assert summary.directory_count == 4
        assert summary.max_depth == 3
        assert summary.root == Path("root")

    def test_carries_the_skipped_list_through(self, make_result):
        skipped = [Skipped(Path("locked"), "Permission denied")]
        assert summarize(make_result([], skipped=skipped)).skipped == tuple(skipped)

    def test_an_empty_scan_totals_to_nothing(self, make_result):
        summary = summarize(make_result([]))
        assert summary.file_count == 0
        assert summary.total_size == 0
        assert summary.by_extension == ()
        assert summary.largest == ()


class TestGroupingByExtension:
    def test_groups_one_extension(self, make_result, make_entry):
        result = make_result([make_entry("a.py", 3), make_entry("b.py", 4)])
        (total,) = summarize(result).by_extension
        assert (total.suffix, total.count, total.size) == (".py", 2, 7)

    def test_puts_the_heaviest_extension_first(self, make_result, make_entry):
        result = make_result(
            [make_entry("a.py", 1), make_entry("b.bin", 500), make_entry("c.md", 50)]
        )
        assert [t.suffix for t in summarize(result).by_extension] == [
            ".bin",
            ".md",
            ".py",
        ]

    def test_breaks_a_tie_on_size_by_count(self, make_result, make_entry):
        result = make_result(
            [make_entry("a.py", 50), make_entry("b.md", 25), make_entry("c.md", 25)]
        )
        assert [t.suffix for t in summarize(result).by_extension] == [".md", ".py"]

    def test_breaks_a_full_tie_alphabetically(self, make_result, make_entry):
        result = make_result(
            [make_entry("a.zig", 10), make_entry("b.py", 10), make_entry("c.md", 10)]
        )
        assert [t.suffix for t in summarize(result).by_extension] == [
            ".md",
            ".py",
            ".zig",
        ]

    def test_treats_extensions_as_case_insensitive(self, make_result, make_entry):
        result = make_result([make_entry("A.PY", 1), make_entry("b.py", 2)])
        (total,) = summarize(result).by_extension
        assert (total.suffix, total.count) == (".py", 2)

    def test_groups_the_files_that_have_no_extension(self, make_result, make_entry):
        result = make_result(
            [make_entry("Makefile", 1), make_entry("LICENSE", 2), make_entry("a.py", 4)]
        )
        by_suffix = {t.suffix: t.count for t in summarize(result).by_extension}
        assert by_suffix == {"": 2, ".py": 1}


class TestLargestFiles:
    def test_lists_the_biggest_first(self, make_result, make_entry):
        result = make_result(
            [make_entry("small", 1), make_entry("big", 900), make_entry("mid", 50)]
        )
        assert [e.path.name for e in summarize(result).largest] == ["big", "mid", "small"]

    def test_keeps_at_most_top_of_them(self, make_result, make_entry):
        result = make_result([make_entry(f"f{i}", i) for i in range(1, 11)])
        assert len(summarize(result, top=3).largest) == 3

    def test_asking_for_more_than_there_are_is_fine(self, make_result, make_entry):
        result = make_result([make_entry("only", 1)])
        assert len(summarize(result, top=99).largest) == 1

    def test_asking_for_none_gives_none(self, make_result, make_entry):
        result = make_result([make_entry("a", 1)])
        assert summarize(result, top=0).largest == ()

    def test_breaks_a_tie_on_size_by_path(self, make_result, make_entry):
        result = make_result(
            [make_entry("z/b.txt", 5), make_entry("a/c.txt", 5), make_entry("a/a.txt", 5)]
        )
        assert [e.path.as_posix() for e in summarize(result).largest] == [
            "a/a.txt",
            "a/c.txt",
            "z/b.txt",
        ]

    def test_a_negative_top_is_refused(self, make_result):
        with pytest.raises(ValueError, match="top"):
            summarize(make_result([]), top=-1)


class TestDeterminism:
    def test_two_summaries_of_one_scan_agree(self, make_result, make_entry):
        result = make_result(
            [make_entry("b.py", 5), make_entry("a.py", 5), make_entry("c.md", 5)]
        )
        assert summarize(result) == summarize(result)


class TestSuffixOf:
    @pytest.mark.parametrize(
        "name,expected",
        [
            ("module.py", ".py"),
            ("MODULE.PY", ".py"),
            ("archive.tar.gz", ".gz"),
            ("Makefile", ""),
            (".gitignore", ""),
            (".env.local", ".local"),
            ("has.two.dots.txt", ".txt"),
            ("trailing.", ""),
        ],
    )
    def test_reads_the_last_extension(self, name, expected):
        assert suffix_of(Path(name)) == expected

    def test_ignores_the_directories_above_the_file(self):
        assert suffix_of(Path("a.md/b/c.py")) == ".py"
