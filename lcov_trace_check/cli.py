"""Command line entry point for the tracefile checker."""
import sys
from pathlib import Path

from .checker import check


def main():
    if len(sys.argv) != 2:
        print("usage: lcov-trace-check FILE", file=sys.stderr)
        return 2
    try:
        if sys.argv[1] == "-":
            data = sys.stdin.buffer.read(2097153)
        else:
            with Path(sys.argv[1]).open("rb") as stream:
                data = stream.read(2097153)
        if len(data) > 2097152 or b"\0" in data or data.startswith(b"\xef\xbb\xbf"):
            raise ValueError()
        text = data.decode("utf-8")
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        lines = [line[:-1] if line.endswith("\r") else line for line in lines]
        if len(lines) > 100000 or any(len(line) > 1024 for line in lines):
            raise ValueError()
    except (OSError, ValueError, UnicodeError):
        print("unreadable", file=sys.stderr)
        return 2
    output, status = check(lines)
    print(output)
    return status
