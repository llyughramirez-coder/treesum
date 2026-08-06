"""Rendering a summary, for a person or for another program."""

from __future__ import annotations

import json

from .summary import Summary

_UNITS = ("B", "KB", "MB", "GB", "TB", "PB")

NO_SUFFIX_LABEL = "(none)"
"""Stands in for the empty suffix, which would otherwise print as nothing."""


def format_size(size: int) -> str:
    """Render a byte count the way a person reads one.

    Powers of 1024, one decimal place, and no decimal on bare bytes because
    ``512.0 B`` reads worse than ``512 B``. Anything past the largest unit
    keeps counting in that unit rather than silently overflowing.

    The unit is chosen against the *rounded* value, not the exact one. One byte
    short of a megabyte is 1023.999 KB, which prints as ``1024.0 KB`` and reads
    like an arithmetic mistake; against the rounded value it moves up a unit and
    prints as ``1.0 MB``.
    """
    if size < 0:
        raise ValueError("size must not be negative")
    if size < 1024:
        return f"{size} B"

    value = float(size)
    for unit in _UNITS[1:]:
        value /= 1024
        if round(value, 1) < 1024 or unit == _UNITS[-1]:
            return f"{value:.1f} {unit}"
    raise AssertionError("unreachable: the last unit always returns")


def render_text(summary: Summary, *, show_skipped: bool = True) -> str:
    """Render a summary as an aligned block of text, ending in a newline.

    Sections with nothing in them are left out entirely rather than printed
    as an empty heading, so an empty directory produces four lines instead of
    a form with all the blanks showing.
    """
    lines = [str(summary.root), ""]
    lines.extend(
        _columns(
            [
                ("files", f"{summary.file_count:,}"),
                ("directories", f"{summary.directory_count:,}"),
                ("total size", format_size(summary.total_size)),
                ("deepest level", str(summary.max_depth)),
            ],
            align="lr",
        )
    )

    if summary.by_extension:
        lines.extend(["", "by extension"])
        lines.extend(
            _columns(
                [
                    (
                        total.suffix or NO_SUFFIX_LABEL,
                        f"{total.count:,}",
                        format_size(total.size),
                    )
                    for total in summary.by_extension
                ],
                align="lrr",
            )
        )

    if summary.largest:
        lines.extend(["", "largest files"])
        lines.extend(
            _columns(
                [
                    (format_size(entry.size), entry.path.as_posix())
                    for entry in summary.largest
                ],
                align="rl",
            )
        )

    if show_skipped and summary.skipped:
        lines.extend(["", f"skipped ({len(summary.skipped):,})"])
        lines.extend(
            _columns(
                [(item.path.as_posix(), item.reason) for item in summary.skipped],
                align="ll",
            )
        )

    return "\n".join(lines) + "\n"


def render_json(summary: Summary, *, indent: int = 2) -> str:
    """Render a summary as JSON, ending in a newline.

    Paths use forward slashes on every platform so that output produced on
    Windows can be compared with output produced anywhere else.
    """
    payload = {
        "root": str(summary.root),
        "files": summary.file_count,
        "directories": summary.directory_count,
        "total_size": summary.total_size,
        "max_depth": summary.max_depth,
        "by_extension": [
            {"suffix": total.suffix, "count": total.count, "size": total.size}
            for total in summary.by_extension
        ],
        "largest": [
            {"path": entry.path.as_posix(), "size": entry.size, "depth": entry.depth}
            for entry in summary.largest
        ],
        "skipped": [
            {"path": item.path.as_posix(), "reason": item.reason}
            for item in summary.skipped
        ],
    }
    return json.dumps(payload, indent=indent) + "\n"


def _columns(rows: list[tuple[str, ...]], *, align: str) -> list[str]:
    """Pad rows into columns, each as wide as its widest cell.

    ``align`` carries one character per column, ``l`` or ``r``. The last
    column is never padded on the right, so nothing trails a line with
    invisible spaces.
    """
    if not rows:
        return []
    last = len(align) - 1
    widths = [max(len(row[index]) for row in rows) for index in range(len(align))]

    rendered = []
    for row in rows:
        cells = []
        for index, cell in enumerate(row):
            if index == last and align[index] == "l":
                cells.append(cell)
            else:
                cells.append(_pad(cell, widths[index], align[index]))
        rendered.append("  " + "  ".join(cells))
    return rendered


def _pad(cell: str, width: int, how: str) -> str:
    return cell.rjust(width) if how == "r" else cell.ljust(width)
