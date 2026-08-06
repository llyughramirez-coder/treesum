"""Turning a scan into the numbers worth printing.

Pure arithmetic over a :class:`~treesum.scanner.ScanResult`. Nothing here reads
the disk, so a summary can be built from entries invented in a test.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .scanner import FileEntry, ScanResult, Skipped


@dataclass(frozen=True)
class ExtensionTotal:
    """How much of the tree one file extension accounts for."""

    suffix: str
    """Lowercased, with its dot. The empty string means no extension."""

    count: int
    size: int


@dataclass(frozen=True)
class Summary:
    """The answer to "what is in this directory"."""

    root: Path
    file_count: int
    directory_count: int
    total_size: int
    max_depth: int
    by_extension: tuple[ExtensionTotal, ...]
    """Heaviest extension first."""

    largest: tuple[FileEntry, ...]
    """Biggest file first, at most ``top`` of them."""

    skipped: tuple[Skipped, ...]


def summarize(result: ScanResult, *, top: int = 5) -> Summary:
    """Reduce a scan to its totals.

    ``top`` caps how many of the largest files are kept. Both orderings are
    total rather than merely sorted: extensions break a tie on size by count
    and then alphabetically, files break a tie on size by path. Two runs over
    an unchanged tree therefore produce byte-identical output, which is what
    makes the result safe to commit or diff.
    """
    if top < 0:
        raise ValueError("top must not be negative")

    counts: dict[str, int] = {}
    sizes: dict[str, int] = {}
    for entry in result.files:
        suffix = suffix_of(entry.path)
        counts[suffix] = counts.get(suffix, 0) + 1
        sizes[suffix] = sizes.get(suffix, 0) + entry.size

    by_extension = tuple(
        ExtensionTotal(suffix=suffix, count=counts[suffix], size=sizes[suffix])
        for suffix in sorted(counts, key=lambda s: (-sizes[s], -counts[s], s))
    )
    ranked = sorted(result.files, key=lambda entry: (-entry.size, entry.path.as_posix()))

    return Summary(
        root=result.root,
        file_count=len(result.files),
        directory_count=result.directory_count,
        total_size=sum(entry.size for entry in result.files),
        max_depth=result.max_depth,
        by_extension=by_extension,
        largest=tuple(ranked[:top]),
        skipped=result.skipped,
    )


def suffix_of(path: Path) -> str:
    """The file's last extension, lowercased, or ``''`` if it has none.

    Only the last one: ``archive.tar.gz`` is ``.gz``. A leading dot is part of
    the name rather than an extension, so ``.gitignore`` has none — which is
    the reading that puts dotfiles together instead of inventing a
    ``.gitignore`` extension with one member.
    """
    return path.suffix.lower()
