"""treesum — summarize a directory tree."""

from .scanner import FileEntry, ScanResult, Skipped, scan

__version__ = "0.1.0"

__all__ = [
    "FileEntry",
    "ScanResult",
    "Skipped",
    "__version__",
    "scan",
]
