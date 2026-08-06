# treesum

Summarize a directory tree: what is in it, how big it is, how deep it goes.

`du` tells you how much space a tree takes. `find | wc -l` tells you how many files
are in it. `treesum` answers the question you usually had in mind when you reached
for either — *what is actually in here?* — in one screen, with no dependencies.

```
$ treesum
.

  files               16
  directories          3
  total size     44.9 KB
  deepest level        2

by extension
  .py     11  42.7 KB
  (none)   3   1.2 KB
  .toml    1    847 B
  .md      1    149 B

largest files
  6.7 KB  tests/test_scan.py
  6.2 KB  tests/test_render.py
  5.5 KB  src/treesum/scanner.py
  5.4 KB  tests/test_summary.py
  5.4 KB  tests/test_cli.py
```

## Install

```
pip install .
```

Python 3.9 or newer. No third-party dependencies, at runtime or otherwise.

You can also run it straight out of a checkout without installing anything:

```
PYTHONPATH=src python -m treesum
```

## Usage

```
treesum [PATH] [options]
```

| Option | What it does |
| --- | --- |
| `-t N`, `--top N` | how many of the largest files to list (default: 5) |
| `-x GLOB`, `--exclude GLOB` | skip anything matching; may be given more than once |
| `-d N`, `--max-depth N` | descend at most N levels below the starting directory |
| `-L`, `--follow-symlinks` | descend into symlinked directories |
| `--json` | write JSON instead of a table |
| `--version` | print the version |

Some things worth knowing:

```
# what is taking up the space in this repo, ignoring the noise
treesum -x .git -x node_modules -x __pycache__ --top 20

# how wide is the top level, without walking the whole thing
treesum --max-depth 1

# feed it to something else
treesum --json | jq '.by_extension[] | select(.count > 100)'
```

Excluded directories are never opened, so `-x node_modules` makes the scan faster
rather than just making the output shorter. A pattern is tried against both the bare
name and the whole path relative to the root, so `-x '*.pyc'` and `-x 'build/*'` both
do what they look like. Matching follows the platform, as `fnmatch` does:
case-insensitive on Windows, case-sensitive elsewhere.

## As a library

The three stages are separate, and only the first one needs a filesystem:

```python
from treesum import scan, summarize, render_text

result = summarize(scan("src", exclude=["__pycache__"]), top=10)

print(result.total_size)                      # 45231
print(result.by_extension[0].suffix)          # '.py'
print([entry.path for entry in result.largest])

print(render_text(result))
```

`scan` returns a `ScanResult`; `summarize` reduces it to a `Summary`; `render_text`
and `render_json` turn that into output. Every one of them is a frozen dataclass, so
you can compare two of them for equality or hold on to one without worrying about it
changing underneath you.

## What it counts, and how

**Extensions** are the last one only, lowercased: `archive.tar.gz` counts as `.gz`.
A leading dot is part of the name rather than an extension, so `.gitignore` has none
and lands in the `(none)` group with `Makefile` and `LICENSE` — which is the reading
that keeps dotfiles together instead of inventing a `.gitignore` extension with one
member in it.

**Depth** counts the directories above a file. A file sitting in the directory you
pointed at is at depth 0. `--max-depth 0` looks only at that directory; `--max-depth 1`
also opens the ones immediately inside it. Directories below the limit are still
counted, because they are visible from where the walk stopped, but their contents are
not.

**Symlinked directories** are not followed unless you ask, since a link pointing at an
ancestor makes the walk endless. Symlinked *files* are always measured by whatever
they point at.

**Nothing it merely cannot read is fatal.** A directory you are not allowed to open,
or a file that disappears between being listed and being measured, gets listed at the
bottom with the reason and the rest of the scan carries on:

```
skipped (2)
  private/          Permission denied
  cache/stale.tmp   No such file or directory
```

Only an unusable starting point — one that does not exist, or is not a directory — is
an error, and that exits 2.

**Output is deterministic.** Two runs over an unchanged tree produce identical bytes,
including in the tie-breaks, so the output is safe to commit or to diff.

## Development

```
pip install -e ".[dev]"
pytest
```

## License

MIT
