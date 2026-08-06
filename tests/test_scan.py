"""Tests for walking a tree."""

from __future__ import annotations

import pytest

from treesum import scan, scanner


def paths(result) -> list[str]:
    return [entry.path.as_posix() for entry in result.files]


class TestFindingFiles:
    def test_reports_every_file_in_a_flat_directory(self, build_tree):
        root = build_tree({"a.txt": 3, "b.txt": 5})
        result = scan(root)
        assert paths(result) == ["a.txt", "b.txt"]
        assert [entry.size for entry in result.files] == [3, 5]

    def test_reports_paths_relative_to_the_root(self, build_tree):
        root = build_tree({"src/deep/file.py": 1})
        assert paths(scan(root)) == ["src/deep/file.py"]

    def test_measures_nested_files(self, build_tree):
        root = build_tree({"a/b/c.bin": 128})
        (entry,) = scan(root).files
        assert entry.size == 128

    def test_finds_nothing_in_an_empty_directory(self, build_tree):
        result = scan(build_tree({}))
        assert result.files == ()
        assert result.directory_count == 0
        assert result.max_depth == 0

    def test_finds_nothing_in_a_tree_of_empty_directories(self, build_tree):
        result = scan(build_tree({}, dirs=["a/b/c"]))
        assert result.files == ()
        assert result.directory_count == 3
        assert result.max_depth == 3

    def test_counts_a_zero_byte_file(self, build_tree):
        result = scan(build_tree({"empty.txt": 0}))
        assert len(result.files) == 1
        assert result.files[0].size == 0


class TestDepth:
    def test_a_file_in_the_root_is_at_depth_zero(self, build_tree):
        root = build_tree({"top.txt": 1})
        assert scan(root).files[0].depth == 0

    def test_depth_counts_the_directories_above_a_file(self, build_tree):
        root = build_tree({"a/one.txt": 1, "a/b/two.txt": 1, "a/b/c/three.txt": 1})
        depths = {entry.path.as_posix(): entry.depth for entry in scan(root).files}
        assert depths == {"a/one.txt": 1, "a/b/two.txt": 2, "a/b/c/three.txt": 3}

    def test_max_depth_reports_the_deepest_directory_reached(self, build_tree):
        root = build_tree({"a/b/c/deep.txt": 1, "shallow.txt": 1})
        assert scan(root).max_depth == 3


class TestCountingDirectories:
    def test_counts_every_directory_below_the_root(self, build_tree):
        root = build_tree({"a/x.txt": 1, "b/c/y.txt": 1})
        assert scan(root).directory_count == 3

    def test_does_not_count_the_root_itself(self, build_tree):
        assert scan(build_tree({"x.txt": 1})).directory_count == 0


class TestExcluding:
    def test_skips_files_matching_a_name_pattern(self, build_tree):
        root = build_tree({"keep.py": 1, "drop.pyc": 1})
        assert paths(scan(root, exclude=["*.pyc"])) == ["keep.py"]

    def test_skips_files_matching_a_path_pattern(self, build_tree):
        root = build_tree({"src/a.py": 1, "build/a.py": 1})
        assert paths(scan(root, exclude=["build/*"])) == ["src/a.py"]

    def test_skips_a_directory_by_name(self, build_tree):
        root = build_tree({"src/a.py": 1, "node_modules/dep/index.js": 1})
        assert paths(scan(root, exclude=["node_modules"])) == ["src/a.py"]

    def test_an_excluded_directory_is_not_counted(self, build_tree):
        root = build_tree({"src/a.py": 1, "vendor/b.py": 1})
        assert scan(root, exclude=["vendor"]).directory_count == 1

    def test_accepts_several_patterns(self, build_tree):
        root = build_tree({"a.py": 1, "b.pyc": 1, "c.log": 1})
        assert paths(scan(root, exclude=["*.pyc", "*.log"])) == ["a.py"]

    def test_no_patterns_excludes_nothing(self, build_tree):
        root = build_tree({"a.py": 1, "b.pyc": 1})
        assert paths(scan(root, exclude=[])) == ["a.py", "b.pyc"]

    def test_a_pattern_that_matches_nothing_is_harmless(self, build_tree):
        root = build_tree({"a.py": 1})
        assert paths(scan(root, exclude=["*.nope"])) == ["a.py"]


class TestMaxDepth:
    def test_zero_looks_only_at_the_root(self, build_tree):
        root = build_tree({"top.txt": 1, "a/inner.txt": 1})
        assert paths(scan(root, max_depth=0)) == ["top.txt"]

    def test_one_opens_the_directories_just_inside(self, build_tree):
        root = build_tree({"top.txt": 1, "a/inner.txt": 1, "a/b/deeper.txt": 1})
        assert paths(scan(root, max_depth=1)) == ["top.txt", "a/inner.txt"]

    def test_a_directory_below_the_limit_is_counted_but_not_entered(self, build_tree):
        root = build_tree({"a/b/deep.txt": 1})
        result = scan(root, max_depth=1)
        assert result.files == ()
        assert result.directory_count == 2

    def test_a_limit_past_the_bottom_changes_nothing(self, build_tree):
        root = build_tree({"a/b/deep.txt": 1})
        assert paths(scan(root, max_depth=99)) == paths(scan(root))

    def test_a_negative_limit_is_refused(self, build_tree):
        with pytest.raises(ValueError, match="max_depth"):
            scan(build_tree({}), max_depth=-1)


class TestBadRoots:
    def test_a_missing_directory_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="no such directory"):
            scan(tmp_path / "nowhere")

    def test_a_file_as_the_root_raises(self, build_tree):
        root = build_tree({"a.txt": 1})
        with pytest.raises(NotADirectoryError, match="not a directory"):
            scan(root / "a.txt")


class TestThingsItCannotRead:
    def test_a_file_it_cannot_measure_is_skipped_rather_than_fatal(
        self, build_tree, monkeypatch
    ):
        root = build_tree({"good.txt": 3, "bad.txt": 3})
        measure = scanner._file_size

        def refuse(path):
            if path.name == "bad.txt":
                raise PermissionError(13, "Permission denied")
            return measure(path)

        monkeypatch.setattr(scanner, "_file_size", refuse)
        result = scan(root)

        assert paths(result) == ["good.txt"]
        assert [(item.path.as_posix(), item.reason) for item in result.skipped] == [
            ("bad.txt", "Permission denied")
        ]

    def test_a_directory_that_links_to_its_own_ancestor_does_not_loop(self, build_tree):
        root = build_tree({"a/keep.txt": 1})
        try:
            (root / "a" / "loop").symlink_to(root, target_is_directory=True)
        except (OSError, NotImplementedError):
            pytest.skip("this platform will not create symlinks here")
        assert paths(scan(root)) == ["a/keep.txt"]


class TestDeterminism:
    def test_two_scans_of_one_tree_agree(self, build_tree):
        root = build_tree(
            {"b.txt": 2, "a.txt": 1, "z/y.txt": 3, "z/x/w.txt": 4},
            dirs=["empty"],
        )
        assert scan(root) == scan(root)

    def test_files_come_back_in_a_stable_order(self, build_tree):
        root = build_tree({"c.txt": 1, "a.txt": 1, "b.txt": 1})
        assert paths(scan(root)) == ["a.txt", "b.txt", "c.txt"]
