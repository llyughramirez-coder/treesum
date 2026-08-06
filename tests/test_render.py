"""Tests for turning a summary into output."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from treesum import Skipped, format_size, render_json, render_text, summarize


def section(text: str, heading: str) -> list[str]:
    """The rows under a heading, up to the blank line that ends the block."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(heading)) + 1
    rows = []
    for line in lines[start:]:
        if not line:
            break
        rows.append(line)
    return rows


@pytest.fixture
def summary(make_result, make_entry):
    return summarize(
        make_result(
            [
                make_entry("src/big.py", 2000),
                make_entry("src/small.py", 1000),
                make_entry("notes.md", 30),
                make_entry("Makefile", 5),
            ],
            directories=1,
            max_depth=1,
            skipped=[Skipped(Path("locked"), "Permission denied")],
        )
    )


class TestFormatSize:
    @pytest.mark.parametrize(
        "size,expected",
        [
            (0, "0 B"),
            (1, "1 B"),
            (512, "512 B"),
            (1023, "1023 B"),
            (1024, "1.0 KB"),
            (1536, "1.5 KB"),
            (2560, "2.5 KB"),
            (1024**2, "1.0 MB"),
            (1024**2 * 3 // 2, "1.5 MB"),
            (1024**3, "1.0 GB"),
            (1024**4, "1.0 TB"),
            (1024**5, "1.0 PB"),
            (1024**6, "1024.0 PB"),
        ],
    )
    def test_renders_a_byte_count(self, size, expected):
        assert format_size(size) == expected

    def test_rounds_up_into_the_next_unit_instead_of_printing_1024(self):
        assert format_size(1024**2 - 1) == "1.0 MB"
        assert format_size(1024**3 - 1) == "1.0 GB"

    def test_refuses_a_negative_size(self):
        with pytest.raises(ValueError, match="negative"):
            format_size(-1)


class TestRenderText:
    def test_opens_with_the_root(self, summary):
        assert render_text(summary).splitlines()[0] == "root"

    def test_ends_with_exactly_one_newline(self, summary):
        text = render_text(summary)
        assert text.endswith("\n")
        assert not text.endswith("\n\n")

    def test_no_line_carries_trailing_whitespace(self, summary):
        for line in render_text(summary).splitlines():
            assert line == line.rstrip()

    def test_reports_the_headline_numbers(self, summary):
        text = render_text(summary)
        assert "files" in text
        assert "3.0 KB" in text

    def test_lines_the_statistics_up(self, summary):
        rows = render_text(summary).splitlines()[2:6]
        assert len(rows) == 4
        assert len({len(row) for row in rows}) == 1

    def test_lines_the_extension_table_up(self, summary):
        rows = section(render_text(summary), "by extension")
        assert len({len(row) for row in rows}) == 1

    def test_lists_extensions_heaviest_first(self, summary):
        rows = section(render_text(summary), "by extension")
        assert [row.split()[0] for row in rows] == [".py", ".md", "(none)"]

    def test_lines_the_largest_files_up(self, summary):
        rows = section(render_text(summary), "largest files")
        starts = {
            row.index(entry.path.as_posix())
            for row, entry in zip(rows, summary.largest)
        }
        assert len(starts) == 1

    def test_names_the_largest_file_first(self, summary):
        assert "src/big.py" in section(render_text(summary), "largest files")[0]

    def test_shows_what_it_could_not_read(self, summary):
        rows = section(render_text(summary), "skipped")
        assert rows == ["  locked  Permission denied"]

    def test_can_be_asked_to_leave_the_skipped_block_out(self, summary):
        assert "Permission denied" not in render_text(summary, show_skipped=False)

    def test_labels_files_that_have_no_extension(self, summary):
        assert "(none)" in render_text(summary)

    def test_is_stable_across_calls(self, summary):
        assert render_text(summary) == render_text(summary)


class TestRenderTextWhenThereIsNothing:
    @pytest.fixture
    def empty(self, make_result):
        return summarize(make_result([]))

    def test_still_reports_the_root_and_the_totals(self, empty):
        lines = render_text(empty).splitlines()
        assert lines[0] == "root"
        assert len(lines) == 6

    def test_leaves_out_the_sections_that_would_be_empty(self, empty):
        text = render_text(empty)
        assert "by extension" not in text
        assert "largest files" not in text
        assert "skipped" not in text

    def test_reports_zero_rather_than_nothing(self, empty):
        assert "0 B" in render_text(empty)


class TestRenderJson:
    def test_produces_parseable_json(self, summary):
        assert isinstance(json.loads(render_json(summary)), dict)

    def test_ends_with_a_newline(self, summary):
        assert render_json(summary).endswith("\n")

    def test_carries_the_totals(self, summary):
        payload = json.loads(render_json(summary))
        assert payload["files"] == 4
        assert payload["directories"] == 1
        assert payload["total_size"] == 3035
        assert payload["max_depth"] == 1

    def test_carries_the_extension_table_in_order(self, summary):
        payload = json.loads(render_json(summary))
        assert [group["suffix"] for group in payload["by_extension"]] == [
            ".py",
            ".md",
            "",
        ]

    def test_carries_the_largest_files_in_order(self, summary):
        payload = json.loads(render_json(summary))
        assert payload["largest"][0] == {
            "path": "src/big.py",
            "size": 2000,
            "depth": 1,
        }

    def test_carries_what_was_skipped(self, summary):
        payload = json.loads(render_json(summary))
        assert payload["skipped"] == [
            {"path": "locked", "reason": "Permission denied"}
        ]

    def test_writes_paths_with_forward_slashes_on_every_platform(self, summary):
        payload = json.loads(render_json(summary))
        assert "\\" not in payload["largest"][0]["path"]
        assert "/" in payload["largest"][0]["path"]

    def test_is_stable_across_calls(self, summary):
        assert render_json(summary) == render_json(summary)
