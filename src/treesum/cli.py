"""The command-line interface."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from . import __version__
from .render import render_json, render_text
from .scanner import scan
from .summary import summarize

EXIT_OK = 0
EXIT_ERROR = 2

DESCRIPTION = "Summarize a directory tree: what is in it, how big it is, how deep it goes."

EPILOG = """\
examples:
  treesum                          summarize the working directory
  treesum src --top 20             the twenty largest files under src
  treesum -x '*.pyc' -x __pycache__
  treesum --max-depth 1            look one level down and stop
  treesum --json | jq .by_extension
"""


def build_parser() -> argparse.ArgumentParser:
    """The argument parser, built separately so tests can inspect it."""
    parser = argparse.ArgumentParser(
        prog="treesum",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="directory to summarize (default: the working directory)",
    )
    parser.add_argument(
        "-t",
        "--top",
        type=int,
        default=5,
        metavar="N",
        help="how many of the largest files to list (default: 5)",
    )
    parser.add_argument(
        "-x",
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="skip anything matching this glob; may be given more than once",
    )
    parser.add_argument(
        "-d",
        "--max-depth",
        type=int,
        default=None,
        metavar="N",
        help="descend at most N levels below the starting directory",
    )
    parser.add_argument(
        "-L",
        "--follow-symlinks",
        action="store_true",
        help="descend into symlinked directories (off by default: links can loop)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="write JSON instead of a table",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"treesum {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the tool and return a process exit code.

    Anything the filesystem refuses, and anything the user asked for that does
    not make sense, becomes one line on stderr and a non-zero code. A tree that
    is partly unreadable is not an error: the parts that could be read are
    reported and the rest is listed under "skipped".
    """
    args = build_parser().parse_args(argv)

    try:
        result = scan(
            args.path,
            exclude=args.exclude,
            max_depth=args.max_depth,
            follow_symlinks=args.follow_symlinks,
        )
        summary = summarize(result, top=args.top)
    except (OSError, ValueError) as error:
        print(f"treesum: {error}", file=sys.stderr)
        return EXIT_ERROR

    output = render_json(summary) if args.json else render_text(summary)
    sys.stdout.write(output)
    return EXIT_OK
