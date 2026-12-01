from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .extract import extract_file
from .llm import ClaudeLLM
from .offline import OfflineLLM
from .report import to_json, to_markdown


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="contract-extractor", description="Extract and verify key contract terms.")
    p.add_argument("files", nargs="+", type=Path, help="plain-text contracts")
    p.add_argument("--offline", action="store_true", help="use the regex baseline instead of Claude")
    p.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = p.parse_args(argv)

    llm = OfflineLLM() if args.offline else ClaudeLLM()
    sys.stdout.reconfigure(encoding="utf-8")
    for path in args.files:
        report = extract_file(path, llm)
        print(to_json(report) if args.json else to_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
