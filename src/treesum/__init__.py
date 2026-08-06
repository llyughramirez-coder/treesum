"""treesum — summarize a directory tree.

The pieces are separate on purpose: :func:`scan` reads the disk, :func:`summarize`
does arithmetic, and the renderers turn the result into text. Only the first of
those needs a filesystem, so the other two are usable on their own.

    >>> from treesum import scan, summarize, render_text
    >>> print(render_text(summarize(scan("src"))))
"""

from .render import format_size, render_json, render_text
from .scanner import FileEntry, ScanResult, Skipped, scan
from .summary import ExtensionTotal, Summary, suffix_of, summarize

__version__ = "0.1.0"

__all__ = [
    "ExtensionTotal",
    "FileEntry",
    "ScanResult",
    "Skipped",
    "Summary",
    "__version__",
    "format_size",
    "render_json",
    "render_text",
    "scan",
    "suffix_of",
    "summarize",
]
