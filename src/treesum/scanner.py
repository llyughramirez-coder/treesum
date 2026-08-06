"""Walking a directory tree and reporting what is in it.

This is the only part of treesum that touches the filesystem. Everything
downstream works from the :class:`ScanResult` it returns, which is why the
summary and the rendering can be tested without building a tree on disk.

A scan never raises for something it merely could not read. A directory it is
not allowed to open, or a file that disappears between being listed and being
measured, is recorded in :attr:`ScanResult.skipped` and the walk carries on.
Reporting most of a large tree is more useful than reporting none of it.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path
from typing import Sequence


@dataclass(frozen=True)
class FileEntry:
    """One file that was found and could be measured."""

    path: Path
    """Where the file is, relative to the scan root."""

    size: int
    """Size in bytes. Symlinks report the size of what they point at."""

    depth: int
    """Directories between the file and the root. A file in the root is 0."""


@dataclass(frozen=True)
class Skipped:
    """Something that could not be read, and what the system said about it."""

    path: Path
    reason: str


@dataclass(frozen=True)
class ScanResult:
    """Everything one walk of a tree found."""

    root: Path
    files: tuple[FileEntry, ...]
    directory_count: int
    max_depth: int
    """Depth of the deepest directory actually descended into."""

    skipped: tuple[Skipped, ...]


def scan(
    root: str | os.PathLike,
    *,
    exclude: Sequence[str] = (),
    max_depth: int | None = None,
    follow_symlinks: bool = False,
) -> ScanResult:
    """Walk ``root`` and report every file under it.

    ``exclude`` holds glob patterns. A pattern is tried against both the bare
    name and the whole path relative to the root, so ``*.pyc`` and
    ``build/**`` both work. An excluded directory is not descended into, which
    is what makes excluding ``node_modules`` fast rather than merely tidy.

    ``max_depth`` limits how far down the walk goes: 0 looks only at the root,
    1 also opens the directories immediately inside it. Directories below the
    limit are still counted, since they are visible from where the walk
    stopped; their contents are not.

    ``follow_symlinks`` controls descent into symlinked *directories* and is
    off by default, because a link pointing at an ancestor makes the walk
    endless. Symlinked files are always measured by their target.

    Raises :exc:`FileNotFoundError` or :exc:`NotADirectoryError` if the root
    itself is unusable, and :exc:`ValueError` for a negative ``max_depth``.
    """
    root_path = Path(root)
    if not root_path.exists():
        raise FileNotFoundError(f"no such directory: {root_path}")
    if not root_path.is_dir():
        raise NotADirectoryError(f"not a directory: {root_path}")
    if max_depth is not None and max_depth < 0:
        raise ValueError("max_depth must not be negative")

    patterns = tuple(exclude)
    files: list[FileEntry] = []
    skipped: list[Skipped] = []
    directory_count = 0
    deepest = 0

    def on_error(error: OSError) -> None:
        skipped.append(Skipped(_relative(error.filename, root_path), _reason(error)))

    walk = os.walk(root_path, onerror=on_error, followlinks=follow_symlinks)
    for current, dirnames, filenames in walk:
        here = Path(current)
        relative_dir = here.relative_to(root_path)
        depth = len(relative_dir.parts)
        deepest = max(deepest, depth)

        kept = sorted(
            name for name in dirnames if not _excluded(relative_dir / name, patterns)
        )
        directory_count += len(kept)
        # Assigning into the list os.walk handed us is how descent is steered.
        dirnames[:] = [] if max_depth is not None and depth >= max_depth else kept

        for name in sorted(filenames):
            relative = relative_dir / name
            if _excluded(relative, patterns):
                continue
            try:
                size = _file_size(here / name)
            except OSError as error:
                skipped.append(Skipped(relative, _reason(error)))
                continue
            files.append(FileEntry(path=relative, size=size, depth=depth))

    return ScanResult(
        root=root_path,
        files=tuple(files),
        directory_count=directory_count,
        max_depth=deepest,
        skipped=tuple(skipped),
    )


def _file_size(path: Path) -> int:
    """Size of one file, following the link if there is one."""
    return path.stat().st_size


def _excluded(relative: Path, patterns: tuple[str, ...]) -> bool:
    """Whether any pattern matches this entry by name or by relative path.

    Matching follows the platform, as ``fnmatch`` does: case-insensitive on
    Windows, case-sensitive everywhere else.
    """
    if not patterns:
        return False
    name = relative.name
    whole = relative.as_posix()
    return any(fnmatch(name, p) or fnmatch(whole, p) for p in patterns)


def _relative(filename: object, root: Path) -> Path:
    """Best effort at expressing an error's path relative to the root."""
    if not isinstance(filename, (str, bytes, os.PathLike)):
        return root
    path = Path(os.fsdecode(filename))
    try:
        return path.relative_to(root)
    except ValueError:
        return path


def _reason(error: OSError) -> str:
    """What the system said, or failing that the name of the exception."""
    return error.strerror or type(error).__name__
