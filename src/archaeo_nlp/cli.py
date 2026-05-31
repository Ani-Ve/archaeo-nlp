from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from archaeo_nlp.pipeline import ArchaeoPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Archaeology NLP: classify reports, extract entities, and parse dates."
    )
    parser.add_argument("text", nargs="?", help="Text to analyze")
    parser.add_argument("--file", type=Path, help="Analyze text from a file")
    parser.add_argument("--demo", action="store_true", help="Run all bundled sample texts")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output")
    return parser


def _print_human(result_dict: dict) -> None:
    doc = result_dict["document_type"]
    print(f"Document type: {doc['pretty_label']} ({doc['confidence']:.0%} confidence)")
    print()

    if result_dict["dates"]:
        print("Dates:")
        for date in result_dict["dates"]:
            print(f"  - {date['raw']} [{date['kind']}]")
        print()

    if result_dict["entities"]:
        print("Entities:")
        for entity in result_dict["entities"]:
            print(f"  - {entity['label']}: {entity['text']}")
        print()

    if result_dict["key_terms"]:
        print("Key domain terms:")
        for item in result_dict["key_terms"]:
            print(f"  - {item['term']} ({item['count']})")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    pipeline = ArchaeoPipeline()

    if args.demo:
        results = pipeline.analyze_samples()
        for result in results:
            payload = result.to_dict()
            if args.json:
                print(json.dumps(payload, indent=2))
            else:
                print("=" * 72)
                print(payload["text"])
                print("-" * 72)
                _print_human(payload)
        return 0

    if args.file:
        result = pipeline.analyze_file(args.file)
    elif args.text:
        result = pipeline.analyze(args.text)
    else:
        parser.print_help()
        return 1

    payload = result.to_dict()
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        _print_human(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
