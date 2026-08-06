"""Shared fixtures."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Mapping, Sequence, Union

import pytest

from treesum.scanner import FileEntry, ScanResult, Skipped


@pytest.fixture
def build_tree(tmp_path: Path):
    """Return a function that builds a directory tree and gives back its root.

    Files are given as a mapping of relative path to contents. An integer means
    a file of exactly that many bytes, which keeps size assertions readable;
    a string is written as UTF-8. Parent directories are created as needed, and
    ``dirs`` adds directories that hold nothing.
    """

    def build(
        files: Mapping[str, Union[int, str]],
        *,
        dirs: Sequence[str] = (),
    ) -> Path:
        for name in dirs:
            (tmp_path / name).mkdir(parents=True, exist_ok=True)
        for relative, contents in files.items():
            path = tmp_path / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(contents, int):
                path.write_bytes(b"x" * contents)
            else:
                path.write_text(contents, encoding="utf-8")
        return tmp_path

    return build


@pytest.fixture
def make_entry():
    """Build a FileEntry without going near a disk."""

    def build(path: str, size: int) -> FileEntry:
        relative = Path(path)
        return FileEntry(path=relative, size=size, depth=len(relative.parts) - 1)

    return build


@pytest.fixture
def make_result():
    """Build a ScanResult from entries, for testing everything downstream of a walk."""

    def build(
        files: Iterable[FileEntry] = (),
        *,
        directories: int = 0,
        max_depth: int = 0,
        skipped: Iterable[Skipped] = (),
    ) -> ScanResult:
        return ScanResult(
            root=Path("root"),
            files=tuple(files),
            directory_count=directories,
            max_depth=max_depth,
            skipped=tuple(skipped),
        )

    return build
